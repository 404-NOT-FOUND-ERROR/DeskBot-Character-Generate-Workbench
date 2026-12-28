"""Batch entry point. A whole new outfit per job. No browser, agent, upload or printer control."""
from studio.common import *
import argparse,datetime,subprocess
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='4')
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def address(code):
    code=safe_id(code)
    if len(code)>36:raise ValueError('项目编号最长 36 位')
    return ROOT/'jobs'/code, ROOT/'runs'/(code+'-fit'),ROOT/'runs'/(code+'-final')
def draft(code,title,wish,story='',*,rounded=False,folds=False):
    d,*_=address(code)
    d.mkdir(parents=True,exist_ok=False)
    note={'title':title,'wish':wish,'story':story,'voice':'','phrase':'','expression':'','life':'沿用同一个伙伴的经历和记忆'}
    note['intent_style']='sculpt'
    note['support_profile']='seats'
    note['upper_check']='paired-v1'
    if folds:note['center_folds']=True
    if rounded:note['body_profile']='rounded'
    dump(d/'role.json',note)
    from studio.turn_jobs import attach
    attach(d,note)
    brief(d)
    return d
FEED=ROOT/'drawing/08/feed'
from studio import intent_window
def intent_brief(who):
    brand='角色名为'+who['title']+'。'+who['wish']+' '+who.get('story','')
    text=(FEED/'intent.txt').read_text(encoding='utf8').replace('{{角色愿望、经历、主轮廓和标志物}}',brand.strip())
    return text.replace('前斜面','后仰 20° 的前斜面').replace('左格整块深色面原样保留，外壳贴着它的外沿收口。',
        '左格深色面含屏幕与边框，保留为一整块空窗，不画表情或孔洞。'+intent_window.FLAT_RULE)

def calibrate_intent(d):
    from importlib import import_module
    cal=import_module('drawing.11.calibrate')
    out=d/'intent/concept'
    rec=cal.report(d/'concept.png',out,read(d/'role.json')['title'])
    if digest(d/'concept.png')!=rec['sha256']:raise ValueError('意向图已更新，请重新校准。')
    return rec

def brief(d):
    who=read(d/'role.json')
    if not who['wish'].strip() or not who['title'].strip():raise ValueError('缺少名字或愿望')
    intent_window.prepare(d,who)
    from studio import turn_jobs
    if turn_jobs.enabled(d):
        turn_jobs.attach(d,who)
        return
    guide=ROOT/'guides'
    from paper07 import attach,RULES,LAYOUT
    attach(d)
    shutil.copyfile(guide/'hero.png',d/'S17-hero.png')
    brand='角色名为'+who['title']+'。'+who['wish']+' '+who.get('story','')
    base='只设计一位原创奇幻桌面伙伴的一整套新外壳。可收藏的哑光软胶手办质感，色块清楚，有一个强烈的主轮廓和一个可通过起伏表达的标志性纹样。让经历在形体上可读。不得沿用以前的衣饰组合。'
    guard='保持内核 20° 后仰角、转轴位置与桌面。正面'+intent_window.FLAT_RULE+'保留头身之间完整水平白缝。侧面与背面只留这条缝。所有功能孔留给后续加工。不可跨缝，不能靠细线、飞片或额外胸饰连接。头部前后有体积，允许丰盈的刘海、帽檐或羽片向前探。下半部稳稳着地，坐姿或无足造型均可。大体块有连续曲面，纹样凸起并用圆润边缘区分。'
    shutil.copyfile(FEED/'S17-front-profile.png',d/'S17-front-profile.png')
    atomic(d/'concept-brief.txt',intent_brief(who))
    atomic(d/'views-brief.txt','\n'.join([brand,base,guard,RULES,LAYOUT]))
    print(d)
def preflight(d):
    from studio import turn_jobs
    if turn_jobs.enabled(d):
        from flow17 import check
        verdict=check(d.name)
        print(d/'precheck/index.html')
        if not verdict['passed']:raise ValueError('画稿预检未通过。'+' '.join(verdict['errors']))
        return verdict['source']
    import run,side_check
    from input_review import feedback
    from inspection import build as review
    from paper07 import measure_views
    run.verify()
    out=d/'precheck'
    out.mkdir(exist_ok=True,parents=True)
    # Remove only the previously derived files for this project's input check.
    for fn in ['geometry-review.json','paper.json','one.npz','four.npz','inputs.json','masks.npz','side-observation.json','preflight.json','feedback.txt','revision-brief.txt','index.html']:
        (out/fn).unlink(missing_ok=True)
    for name in ('front','back','left','right'):
        (out/'views'/(name+'.png')).unlink(missing_ok=True)
    try:
        if not (d/'sheet.png').is_file():raise FileNotFoundError('未找到 sheet.png。请放入本套角色的四视图。')
        from view_order import guard
        from paper07 import mark
        record=mark(d,out,guard(out,measure_views(d/'sheet.png',out,(d/'paper-07.json').is_file())))
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        problem=str(exc) if isinstance(exc,(FileNotFoundError,ValueError)) else '四视图文件无法解码，请检查 sheet.png。'
        if isinstance(exc,subprocess.SubprocessError):problem='四面原图复核未完成，暂不进入混元。请检查本机 Node.js。'
        stopped={'passed':False,'errors':[problem],'warnings':[]}
        dump(out/'preflight.json',stopped)
        atomic(out/'revision-brief.txt',feedback(stopped))
        review(out,read(d/'role.json'),stopped)
        raise
    if not record['passed']:
        atomic(out/'revision-brief.txt',feedback(record))
        review(out,read(d/'role.json'),record)
        raise ValueError('输入预检失败。本次不调用混元。'+str(record['errors']))
    side=side_check.estimate(out)
    val=side['estimate_y_mm']
    advice='侧视玻璃边缘不可见，需在三维阶段再测。'
    if val is not None:
        advice='侧视可见玻璃相对内核估计偏移 %+.2f mm。'%val
        if abs(val)>8.:
            advice+='这项经验预警来自一个角色。建议让头部相对底座往'+('后' if val>0 else '前')+'回收，保持屏幕角度，重新对照投影。'
    atomic(out/'feedback.txt',advice+'\n只用于上游造型参考，不代替实际装配检查。')
    atomic(out/'revision-brief.txt',feedback(record,side))
    print('画稿预检',review(out,read(d/'role.json'),record,side))
    print(advice)
    return digest(d/'sheet.png')
def build(code,mode,source=None,no_render=False,external=None,local=False):
    d,base,final=address(code)
    if not __debug__:raise RuntimeError('请启用 Python 断言')
    if not d.is_dir():raise FileNotFoundError(str(d))
    # Never publish old manufacturing data when the input is changed.
    if (d/'result.json').exists():raise FileExistsError('此版本已完成，请建立新编号')
    from studio import turn_jobs
    if turn_jobs.enabled(d):
        if source:raise ValueError('新流程需重新验证本套四面与原模，不跨项目复用。')
        from flow17 import execute
        result=execute(code,external=external,render=not no_render,mode=mode,local=local)
        if not result['passed']:
            reason='工程验证未通过，请先核对失败部位。' if result['route']=='engineering_review' else '原模回投未通过，先修改画稿。'
            raise ValueError(reason+' '.join(result['errors']))
        return result
    inp=preflight(d)
    if mode not in ('auto','plain','relief'):raise ValueError('未知制壳模式')
    root=base
    origin=d/'started.json'
    prev=read(origin) if origin.is_file() else {}
    if external and (source or mode=='relief'):raise ValueError('外部四图原模不与本机重算或附加浮雕混用')
    if origin.is_file() and bool(external)!=bool(prev.get('external_sha256')):raise ValueError('切换原模来源请另建新编号')
    if external:
        from web_model import check_file
        external=Path(external)
        provenance=check_file(external)
        if prev and (prev['external_sha256']!=provenance['sha256'] or prev['artwork']!=inp):
            raise ValueError('重试须使用同一原模和同一画稿')
        if not prev and base.exists():raise ValueError('运行目录已被占用，请换新编号')
    import pipeline_v3,lightweight
    from selection import optional_relief
    if source:
        ref=ROOT/'runs'/safe_id(source)
        assert digest(ref/'sheet.png')==inp and digest(ref/'role.json')==digest(d/'role.json')
    if not base.exists():base.mkdir()
    for filename in ('role.json','sheet.png','concept.png','concept-prompt.txt','sheet-prompt.txt'):
        path=d/filename
        if path.exists():
            target=base/filename
            if target.exists() and digest(path)!=digest(target):raise ValueError('换图或更换角色请使用新编号')
            shutil.copyfile(path,target)
    job=dict(job=code,start_utc=stamp(),artwork=inp,project=mode,reuse_raw=source,models=['one','four'],agent_runtime=False)
    if external:
        job.update(external_sha256=provenance['sha256'],models=['four'],project='external',generator='user_import',inference=False)
    from paper07 import ports_in_geometry
    four_view=(d/'paper-07.json').is_file()
    if four_view:
        job['projection']={'policy':'rear_ports_after_boolean','source':digest(ROOT/'paper07.py'),'guide':digest(d/'paper-07.json')}
    dump(d/'started.json',job)
    from collection_plan import snapshot
    from revision07 import after_fit
    with after_fit(d,base,final),snapshot(d) as arrangement,ports_in_geometry(four_view):
        if external:
            from web_model import engineer
            engineer(base,external,provenance)
            choice=dict(selected='plain',reason='从外部四视图 GLB 保留原有雕刻，未添加色块浮雕。',printed=False,source=provenance)
        else:
            pipeline_v3.start(base,'all' if mode=='plain' else 'geometry',ref if source else None)
            if mode!='plain':root,choice=optional_relief(base,final,mode=='auto')
            else:choice=dict(selected='plain',reason='选择基础造型。',printed=False)
    out=root/'four/shell'
    dump(d/'selection.json',choice)
    dump(out/'selection.json',choice)
    lightweight.recipe(out,8)
    if not no_render:
        run([sys.executable,'-u',ROOT/'look.py',root,'publish'],timeout=2100,log=d/'publish.log')
        assert read(out/'scene_check.json')['alignment_ok']
    spec=read(out/'manifest.json')
    assert spec['identity']['layout']==arrangement
    eight=read(out/'study/infill-8/slice.json')
    assert spec['geometry_validated'] and spec['projection_validated'] and eight['slice_ok']
    assert digest(d/'sheet.png')==inp and digest(d/'role.json')==digest(root/'role.json')
    report={**job,'finish_utc':stamp(),'folder':out.relative_to(ROOT),'selection':choice,'parts':spec['sha256'],'grams':eight['total_grams'],
            'seconds':eight['total_seconds'],'files':{p['project']:p['sha256'] for p in eight['projects']},
            'physical_verified':False,'magnet_measured':False,'rendered':not no_render}
    from wardrobe import passport
    dump(d/'set.json',passport(out,read(d/'role.json')))
    from kit import pack
    from inspection import build as review
    rev=d/'precheck'
    review(rev,read(d/'role.json'),read(rev/'preflight.json'),read(rev/'side-observation.json'),out)
    report['package']=pack(out,d/(code+'-A1mini.zip'))
    dump(d/'package.json',report['package'])
    dump(d/'result.json',report)
    print('数字试制完成',out)
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('step',choices=['new','revise','brief','oblique','intent','check','build'])
    p.add_argument('code')
    p.add_argument('--as-code',help='退回重画时创建新编号，保留原任务')
    p.add_argument('--rounded',action='store_true',help='对圆润衣身启用单独的斜侧体量预检')
    p.add_argument('--folds',action='store_true',help='仅对胸前三瓣抱物启用两道凹槽检查')
    p.add_argument('--title');p.add_argument('--wish');p.add_argument('--story',default='')
    p.add_argument('--mode',choices=['auto','plain','relief','contour'],default='auto')
    p.add_argument('--reuse-raw',help='Optional previous run with exactly the same artwork')
    p.add_argument('--no-render',action='store_true')
    p.add_argument('--import-glb',type=Path,help='匹配本任务四视图的外部原模，不调用本地生成器')
    p.add_argument('--local',action='store_true',help='仅用于有意运行本机 2mv 对照')
    arg=p.parse_args()
    if arg.step=='new':
        if not arg.title or not arg.wish:p.error('new 需要 --title 和 --wish')
        draft(arg.code,arg.title,arg.wish,arg.story,rounded=arg.rounded,folds=arg.folds)
    elif arg.step=='revise':
        if not arg.as_code:p.error('revise 需要 --as-code 新任务编号')
        from studio.turn_revision import create
        print(create(address(arg.code)[0],arg.as_code))
    elif arg.step=='brief':brief(address(arg.code)[0])
    elif arg.step=='oblique':
        d=address(arg.code)[0]
        rec=intent_window.review_job(d)
        print(rec['output'],rec['errors'])
        if not rec['passed']:sys.exit(2)
        from studio import turn_jobs
        if turn_jobs.enabled(d) and not turn_jobs.approved_intent(d):
            print('空窗已通过，头身分界仍须重绘。请留出连续水平缝后重新核对意向。')
            sys.exit(2)
    elif arg.step=='check':preflight(address(arg.code)[0])
    elif arg.step=='intent':
        d=address(arg.code)[0]
        rec=calibrate_intent(d)
        print(rec['route'],rec['errors'],d/'intent/concept/index.html')
    elif arg.step=='build':build(arg.code,arg.mode,arg.reuse_raw,arg.no_render,arg.import_glb,arg.local)
