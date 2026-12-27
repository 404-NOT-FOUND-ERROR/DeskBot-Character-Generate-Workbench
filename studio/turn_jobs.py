"""Current desktop handoff. The only actionable pointer is the verified sheet-state.
The prior approved drawings remain in the per-hash history, never as the active view list.
"""
import html, subprocess
from pathlib import Path
from studio.common import ROOT, atomic, dump, read, digest, signature
from studio import intent_window
from studio.turnaround import BASE,PLATE,ORDER,LABEL,SPEC,refs,policy,LIMITS

TURN='turn-17.json'
IMPORTS={'front':'01-front.png','left':'02-right.png','back':'03-back.png','right':'04-left.png'}

def support_rule(who):
    from studio.turn_reserve import basis
    # Older sealed studies retain their exact evaluation, including their
    # original role data. All newly authored projects reserve the S17 seats.
    if 'support_profile' not in who:return {}
    if who['support_profile']!='seats':raise ValueError('请使用 S17 固定座预检。')
    opts=dict(seats=basis())
    if who.get('center_folds'):
        from studio.turn_detail import rule
        opts['folds']=rule()
    return opts

def enabled(d):
    return bool(d and (d/TURN).is_file())

def attach(d,who):
    from studio.turn_revision import redraw_hint
    refs()
    body=('把侧视图的抱物与后背画出足够纵深。宽度和厚度要能一起解释图二圆润饱满的衣身。'
          if who.get('body_profile')=='rounded' else '')
    supports=support_rule(who)
    if supports.get('folds'):
        body+=('把前胸抱物分成三瓣，有突出的大中瓣和两瓣圆润的小侧瓣，两道圆底凹槽分明。'
               '从侧面也能看到中间一瓣探在两侧前方，只有颜色变化不够。')
    if supports:
        body+=('正背两面留足两侧的宽度。眼高到下颊处，头宽约为空窗宽度的 1.6 倍，'
               '耳朵或卷发要从饱满的腮部向外隆起。下半身两侧也要够宽，接近空窗宽度的 1.2 倍。不要画出任何连接件。')
    for f in ('S17-four.png','S17-keep.png'):
        atomic(d/f,(PLATE/f).read_bytes())
    atomic(d/'views-brief.txt',
        '图一是真实内核的四向正交投影，图二是同一角色经核对的右前意向。严格按图一的大小、位置和间距，重绘成图二的同一个角色。'
        '请交付一张方形 2×2 排版的白底图。左上正面，右上角色自己的右侧面（脸朝右），左下背面，右下角色自己的左侧面（脸朝左）。'
        '四面都能容下对应的灰色内核。保留完整水平白缝，两段分别对齐白缝和桌面。正面的深色一体空窗包括窄框和双麦，保持平整纯色，'
        '不画内圈、表情、反光和孔洞。只沿用意向图已有的额头前探，保住中间横向滑动区域。左右各自严格侧视，保留 20° 后仰平面。'
        '两张侧面看不到正面的深色面，只保留与底图相同的直斜边。衣身高度约占各格的 26%。'
        '同一件标志物绕到背后要对应换边，不复制。大体块有厚度，小细节用有根的圆钝浮雕。'
        '不要加外壳底托、第二层框、工程孔、悬空件、地面阴影、网格、文字、编号或分格线。'
        '\n角色  '+who['title']+'\n愿望  '+who['wish']+'\n'+body+'\n'+redraw_hint(d))
    dump(d/TURN,dict(schema=17,version=policy,plate=refs(),limits=signature(LIMITS),automatic_upload=False,**supports))
    atomic(d/'sheet-prompt.txt',(d/'views-brief.txt').read_bytes())

def approved_intent(d):
    c=intent_window.current_job(d)
    if not c or not c['passed'] or c.get('joint',{}).get('review'):return None
    return d/'intent/45'/c['output']

def handoff(d):
    art=approved_intent(d)
    if not art:raise ValueError('导入并通过右前 45° 意向复核，再制作四视图。')
    if digest(d/'S17-four.png')!=refs():raise ValueError('请恢复对应的四视投影。')
    return [d/'S17-four.png',art]

def redraw_input(d):
    """Offer a single underlay & a ready-to-copy brief, only for the active revision."""
    from studio.turn_revision import lineage
    if not approved_intent(d):raise ValueError('请先通过意向检查。')
    if (d/'sheet.png').exists():
        state=current(d,True)
        if not state or not state.get('guide') or state.get('passed'):return None
        rel=state['guide']; expected=state['guide_sha256']
        note=d/'precheck/revision-brief.txt'
        if state['note_sha256']!=digest(note):raise ValueError('修改建议已变化，请重新核对。')
    else:
        history=lineage(d)
        if not history or not history[-1].get('guide'):return None
        rel='revision/underlay.png';expected=history[-1]['guide']
        if digest(d/'oblique.png')!=history[-1]['oblique']:return None
        note=d/'revision/advice.txt'
    file=d/rel
    if not file.resolve().is_relative_to(d.resolve()) or file.name!='underlay.png' or digest(file)!=expected:
        raise ValueError('校正底图已变更。')
    role=read(d/'role.json')
    msg=('只附一张校正底图。按图重绘同一款收藏手办的四面正交产品照。保留方形画幅、四格位置、留白比例、'
        '各格的外轮廓与落地高度。正面、朝右的侧面、背面、朝左的侧面依次排列，不能交换。'
        '深墨色纯色空窗和头身之间四条细白缝都保持原位。两侧斜边保持平直。'
        '保留这版已经修正的宽度与厚度，重绘边缘和立体细节，圆润转面，实心浮雕和清楚的层次。'
        '纯白底无投影。没有文字、尺寸、分隔线、表情、麦克风孔或额外边框。'
        '\n角色  '+role['title']+'\n愿望  '+role['wish']+'\n'
        '下面的反馈对应修正前的旧图，参考图已作位置补偿，请勿重复缩放。\n'+note.read_text(encoding='utf8').strip())
    return file,msg

def stamps(d):
    from studio.turn_revision import lineage
    if not (d/'oblique.png').is_file():raise ValueError('请先导入 45° 意向并检查空窗。')
    if not (d/'sheet.png').is_file():raise ValueError('请导入四视图原稿。')
    marker=read(d/TURN)
    if marker['plate']!=refs() or marker['version']!=policy or marker['limits']!=signature(LIMITS):
        raise ValueError('预检基准已更新，请复制愿望重新检查。')
    supports=support_rule(read(d/'role.json'))
    if any(marker.get(k)!=supports.get(k) for k in ('seats','folds')):raise ValueError('固定件或胸前细节基准变化，请重新准备画稿。')
    return dict(sha256=digest(d/'sheet.png'),oblique=digest(d/'oblique.png'),**supports,
           plate=refs(),role=digest(d/'role.json'),limits=signature(LIMITS),version=policy,
           history=signature(lineage(d)))

def invalidate(d):
    dump(d/'sheet-state.json',dict(checked=False,passed=False))
    dump(d/'precheck/preflight.json',dict(passed=False,errors=['请复核当前版本。']))
    dump(d/'precheck/dispatch.json',dict(passed=False,views={}))
    atomic(d/'precheck/index.html','<!doctype html><meta charset="UTF-8"><title>等待复核</title><p>当前画稿尚未完成复核。</p>')

def current(d,verify=False):
    try:
        state=read(d/'sheet-state.json')
        if not state['checked'] or any(state.get(k)!=v for k,v in stamps(d).items()):return None
        if state['report']!=digest(d/'precheck/preflight.json') or state['gate']!=digest(d/'turn/gate.json'):return None
        if state['passed']:
            p=approved_intent(d)
            if not p or digest(p)!=state['hero'] or state['dispatch']!=digest(d/'precheck/dispatch.json'):return None
            if verify:
                s=read(d/'precheck/dispatch.json')
                if not s['passed'] or s['source']!=state['sha256'] or s['oblique']!=state['oblique']:return None
                if digest(d/'turn'/s['sheet'])!=s['ready'] or digest(d/'turn/intent-proof.png')!=state['hero']:return None
                for k,name in IMPORTS.items():
                    if digest(d/'precheck'/s['directory']/name)!=s['views'][k]['sha256']:return None
        return state
    except (OSError,ValueError,KeyError,TypeError):return None

def guide_hashes(d):
    if (d/'revision/underlay.png').is_file():yield digest(d/'revision/underlay.png')
    for path in (d/'turn/feedback').glob('*/underlay.png'):yield digest(path)
    for path in (BASE/'cases').glob('*/audit/underlay.png'):yield digest(path)
    for a in ('volume','reserve'):
        for path in (BASE/a).glob('*/underlay.png'):yield digest(path)
    yield from SPEC['files'].values()

def public_check(d,gate,rules):
    from studio.turn_revision import lineage
    invalidate(d)
    src=d/'sheet.png';dst=d/'turn';out=d/'precheck'
    state=stamps(d)
    prior=lineage(d)
    stopped=dict(passed=False,route='intent',physical_verified=False,external_dispatch=False)
    if not approved_intent(d):
        r=dict(stopped,errors=['先通过右前 45° 意向复核，包括头身转缝。'])
    elif state['sha256'] in set(guide_hashes(d)):
        r=dict(stopped,route='redraw',errors=['导入的是参考底图。请重绘后再检查。'])
    elif any(q['original']==state['sha256'] for q in prior):
        r=dict(stopped,route='redraw',errors=['该原稿已退回。请按上轮反馈修改对应视图，并导入新图。'])
    else:
        r=gate(src,d/'oblique.png',dst,rules,hero=approved_intent(d))
        if r['passed'] and any(q['registered']==r['ready'] for q in prior):
            r=dict(stopped,route='redraw',errors=['本次校准后的四面和退回版本相同，请重绘后再导入。'])
    if state!=stamps(d):raise ValueError('复核中输入有变化，请重新导入。')
    if r['passed']:
        from studio.turn_evidence import side_room,diagonal
        from studio.turn_volume import compare,mode
        r['depth_observation']=side_room(dst/r['output'])
        r['perspective_warning']=diagonal(dst/r['output'],dst/'intent-proof.png')
        v=r['volume']=compare(dst/r['output'],dst/'intent-proof.png',mode(read(d/'role.json')))
        issues=[] if v['passed'] else [v['tip']]
        if state.get('seats'):
            from studio.turn_reserve import check as check_reserve
            seats=r['reserve']=check_reserve(dst/r['output'])
            if seats['settings']!=state['seats']:raise ValueError('固定件基准变化。')
            issues+=seats['errors']
        if state.get('folds'):
            from studio.turn_detail import art
            detail=r['folds']=art(dst/r['output'])
            if not detail['passed']:issues.append(detail['tip'])
        if issues:
            r.update(passed=False,route='redraw',errors=issues)
            atomic(dst/'next.txt','\n'.join(issues))
    dump(dst/'gate.json',r)
    state.update(passed=r['passed'],checked=True,gate=digest(dst/'gate.json'))
    if r['passed']:
        folder='ready/'+signature([r['source'],r['hero_sha256'],r['ready']])[:24]
        record=dict(passed=True,source=r['source'],oblique=state['oblique'],ready=r['ready'],
            hero=r['hero_sha256'],directory=folder,sheet=r['output'],views={},upload=False,
            info='文件名采用角色自己的左右。45° 意向仅用于核对。')
        for k,name in IMPORTS.items():
            original=dst/'measure/views'/(k+'.png')
            atomic(out/folder/name,original.read_bytes())
            atomic(out/'views'/(k+'.png'),original.read_bytes())
            record['views'][k]=dict(name=name,sha256=digest(original),label=LABEL[k])
        dump(out/'dispatch.json',record)
        state.update(dispatch=digest(out/'dispatch.json'),hero=r['hero_sha256'])
        note='四面均已复核。取本次交付目录中的四个方向，正面为主图。右前意向保留给原模回投。'
        if r['depth_observation']['tip']:note+='\n'+r['depth_observation']['tip']
        if r['volume']['tip']:note+='\n'+r['volume']['tip']
        auto=r['identity'].get('automatic')
        if auto:
            note+=f"\n自动追踪 {len(auto['points'])} 处强调色。色块用于核对方向，具体造型还需看原图。"
            for warning in auto['warnings']:note+='\n'+warning
    else:
        note='请保留原意向、白缝、接地高度和斜面方向，重画以下部分。\n'+'\n'.join(r['errors'])
        tr=r.get('turn',{})
        v=r.get('volume',{})
        adjust=not v.get('passed',True) and v.get('suggested_guide_factor')
        pads=r.get('reserve',{}).get('guide',{})
        if tr.get('window') and len(tr['views'])==4 and (adjust or any(pads.values()) or tr['errors'] or r.get('secondary',{}).get('issues')):
            fb=dst/'feedback'/state['sha256'][:24]
            try:
                args=['node',str(BASE/'return.cjs'),str(src),str(dst/'turn.json'),str(fb)]
                if adjust or pads:args.extend(map(str,[adjust or 1.,pads.get('head_mm',0.),pads.get('body_mm',0.)]))
                subprocess.run(args,
                  capture_output=True,timeout=50,check=True)
                if read(fb/'underlay.json')['source']==state['sha256']:
                    state['guide']=(fb/'underlay.png').relative_to(d).as_posix()
                    state['guide_sha256']=digest(fb/'underlay.png')
                    note+='\n可选用本轮校正底图作为重绘参考，保留位置和比例，重绘所有外表细节。底图仅供重绘。'
            except (OSError,subprocess.SubprocessError,ValueError,KeyError):
                note+='\n本次尺寸偏差太大，请从原机底图重绘。'
    dump(out/'preflight.json',r)
    state['report']=digest(out/'preflight.json')
    atomic(out/'revision-brief.txt',note)
    state['note_sha256']=digest(out/'revision-brief.txt')
    atomic(out/'feedback.txt',note)
    atomic(out/'index.html',page(d,state,r,note))
    if any(state.get(k)!=v for k,v in stamps(d).items()):raise ValueError('复核期间画稿已变更。')
    dump(d/'sheet-state.json',state)
    if not current(d,True):
        invalidate(d);raise ValueError('本次复核已失效。')
    if state.get('guide'):
        img,msg=redraw_input(d)
        atomic(img.with_name('redraw.txt'),msg)
    return r

def page(d,state,r,note):
    name=html.escape(read(d/'role.json')['title'])
    tag='可进入三维' if state['passed'] else '退回重绘'
    blocks=[]
    def add(path,title):
        if path.is_file():
            blocks.append('<figure><img src="../'+path.relative_to(d).as_posix()+'"><figcaption>'+title+'</figcaption></figure>')
    if approved_intent(d):add(approved_intent(d),'右前意向 · 不参与对位')
    add(d/'sheet.png','原始四视图')
    if state.get('guide'):add(d/state['guide'],'位置反馈底图 · 只用于重绘')
    if state['passed']:add(d/'turn'/r['output'],'实交四视图 · 双麦归入统一空窗')
    metrics=[]
    for k,p in r.get('turn',{}).get('views',{}).items():
        metrics.append(f"{LABEL[k]}　高 {p['height_mm']:.1f} mm")
    if state['passed']:
        w=r['perspective_warning']
        if w['available']:metrics.append(f"斜侧宽度估算偏差 {w['width_pct']:+.1f}% · 提示")
        for k,v in r['depth_observation']['profiles'].items():
            metrics.append(f"{LABEL[k]}前侧绘制余量 {v['front']:.1f} mm")
        for pair,v in r['turn']['post']['opposed'].items():
            metrics.append(('左右' if pair=='left_right' else '前后')+f"轮廓重合 {v['whole']:.1%}")
    auto=r.get('identity',{}).get('automatic')
    if r.get('reserve'):
        h=r['reserve']
        metrics.append(f"固定座正背投影 24 处 · 最少余量 {h['minimum_mm']:+.2f} mm · {h['failed']} 处需加宽")
    if r.get('folds',{}).get('available'):
        l,rgt=r['folds']['response']
        metrics.append(f"前胸两道分界亮度差 {l:.1f} 和 {rgt:.1f} · 三维阶段另测实体起伏")
    if r.get('volume',{}).get('available'):
        volume=r['volume'];lo,hi=volume['range_pct']
        metrics.append(('圆润坐姿复核' if not volume['warning_only'] else '宽度提示')+f' {lo:+.1f}% 至 {hi:+.1f}%')
    if auto:
        for i,item in enumerate(auto['points'],1):
            pos=[LABEL[k]+f" {v[0]['x']:.0%}" for k,v in item['views'].items() if v]
            metrics.append(f"色块 {i} 中心距画面左缘　"+('　'.join(pos) or '无可靠匹配'))
    return f'''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{name} · 画稿复核</title><style>body{{max-width:1180px;margin:auto;padding:4vw;font:16px/1.65 system-ui;color:#163f3b;background:#f6f4ed}}
small{{letter-spacing:2px}}section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr));gap:18px}}
figure{{margin:0;border-radius:18px;background:white;padding:16px}}img{{width:100%}}p{{white-space:pre-wrap}}
li{{display:inline-block;padding:6px 14px;background:#e5ebdf;border-radius:8px;margin:4px}}ul{{padding:0}}</style>
<small>DESKBOT　 /　 02　画稿复核　 /　 {state['sha256'][:12]}</small><h1>{name}　·　{tag}</h1>
<p>{html.escape(note)}</p><section>{''.join(blocks)}</section><ul>{''.join('<li>'+t+'</li>' for t in metrics)}</ul>
<a href="preflight.json">详细检查记录</a>　<a href="revision-brief.txt">复制本轮说明</a></html>'''
