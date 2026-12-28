"""Create the local, offline comparison without altering any reference image."""
from web_round import *
import json

ORDER=('front','left','back','right','intent45')
TITLES={
    'ember':('烤霞','抱住第一只可颂','原图复跑','头上两道角纹，耳下两绺卷毛，怀里三瓣酥皮。看这些起伏能否在去掉颜色之后依然清晰。'),
    'sprig':('眠梭','替星星守夜','原图复跑','检查翅膀的三层褶边、上扬的额卷和怀里的星星。星星的颜色很醒目，白模还要看得见五角。'),
    'dew-wide':('搭便车','陪蜗牛走完一片叶子','叶毯加宽','左上角的一只小蜗牛会绕到背面的右边。这次把卷边向两侧展开，给叶毯里的固定座腾出位置。')}
NEAR={
    'ember':[['角纹','front',.392,.217,3.65],['耳下卷毛','left',.465,.505,3.1],['三瓣酥皮','front',.50,.77,3.15],['尾巴','back',.54,.83,3.1]],
    'sprig':[['额卷','front',.5,.2,3.0],['翅膀','front',.25,.487,3.15],['小星星','front',.5,.76,3.2]],
    'dew-wide':[['蜗牛','left',.45,.311,3.7],['月牙','right',.576,.49,3.3],['叶毯','front',.5,.799,2.7]]}

def href(p):
    p=p.resolve()
    if not p.exists():raise FileNotFoundError(p.name)
    return os.path.relpath(p,PAGE).replace('\\','/')

def stats(record):
    return {k:record[k] for k in ('mean','worst','max_p95_mm','passed','errors')}|dict(
        oblique=record['holdout']['oblique_iou'],relative=record['optical'].get('tilt_fit_deg'),
        folds=record.get('folds',{}).get('response'),scores={k:v['iou'] for k,v in record['orthos'].items()})

def shell_views(folder,detail,*,current=False):
    names={k:k for k in ORDER} if current else {'front':'front','left':'side','back':'back','intent45':'intent45'}
    photos={k:href(folder/f'clay-{name}.png') for k,name in names.items()}
    comp=detail['comparison']
    return dict(photos=photos,cheek=comp['cheek'],side=comp['side'],note=comp['note'],
                raw=detail.get('raw',{}).get('response'),final=detail.get('final',{}).get('response'))

def actual(key,d,job,selected):
    # Empty folders, archived 17 data and an input alone never create a new result.
    if key!='ember':return None
    key='ember-solid'
    d,job=paths(key)
    if not (job/'four/import.json').exists():return None
    base=job/'four'
    r=read(d/'web/file.json')
    check=check_file(base/'raw.glb')
    if check!=r['source'] or proof(key)!=r['handoff_sha256'] or flow17.origin(job,'four',False)!='import':
        raise ValueError('外部文件与交接记录不一致。')
    if not (d/'model-state.json').exists():return None
    st=read(d/'model-state.json')
    audit=base/'projection-audit.json'
    eng=st.get('route')=='engineering_review'
    evidence=d/'precheck/engineering-review.json' if eng else audit
    if (st['source']!=check['sha256'] or st['evidence_sha256']!=digest(evidence)
        or read(audit)['submitted']!=check['sha256'] or digest(d/'precheck/projection-audit.json')!=digest(audit)):
        raise ValueError('原模复核记录不同。')
    photos={view:'media/raw-'+view+'.png' for view in ORDER}
    new=dict(photos=photos,stats=stats(read(audit)),
        report='evidence/raw/projection-review.html',triangles=check['triangles'],sha256=check['sha256'])
    if eng:new['engineering']=st['errors']
    if selected:
        from studio.turn_detail import study
        sh=selected/'four/shell'
        sl=read(sh/'slice.json')
        if not sh.resolve().is_relative_to(job) or digest(sh.parent/'raw.glb')!=check['sha256'] or not sl['slice_ok']:
            raise ValueError('制壳来源变化。')
        new['trial']=dict(url='index.html#make',grams=sl['total_grams'],seconds=sl['total_seconds'])
        new['shell']=shell_views(sh/'studio18',study(selected),current=True)
        new['shell']['photos']={view:'media/clay-'+view+'.png' for view in ORDER}
    return new

def row(key,selected=None):
    d,job=paths(key)
    files,rec=verify_inputs(key)
    proof(key)
    h=read(d/'web/handoff.json')
    if digest(d/'web'/(key+'-four.zip'))!=h['zip_sha256']:raise ValueError('图片包有变化。')
    g=read(d/'turn/gate.json')
    old=CASES[key]
    gallery=OLD/'media'/old
    source=ROOT/'runs'/('ember-crest-turn' if key=='ember' else 'turn-'+old)
    views=g['turn']['views']
    metrics=g['reserve']
    fields={group:min(x['margin_mm'] for x in metrics['rings'] if x['group']==group) for group in ('head','body')}
    location=PAGE/'inputs'/d.name
    for entry in rec:
        photo=files/entry['file']
        atomic(location/entry['file'],photo.read_bytes())
    atomic(location/'intent.png',(d/'turn/intent-proof.png').read_bytes())
    atomic(location/'gate.json',(d/'turn/gate.json').read_bytes())
    atomic(location/'four.zip',(d/'web'/(key+'-four.zip')).read_bytes())
    dump(location/'handoff.json',h|dict(directory='.'))
    shapes={k:href(location/x['file']) for k,x in zip(ORDER,rec)}
    shapes['intent45']=href(location/'intent.png')
    recent=actual(key,d,job,selected)
    oldraw={}
    for k,rec1 in zip(ORDER,rec+[None]):
        raw=source/'four'/(k+'.png')
        media=gallery/('four-45.png' if k=='intent45' else 'raw-'+k+'.png')
        if raw.exists() and digest(media)!=digest(raw):raise ValueError('基准白模视角发生变化。')
        if k!='intent45' and h['identical_to_baseline'] and digest(gallery/('input-'+k+'.png'))!=rec1['sha256']:
            raise ValueError('基准输入的朝向不匹配。')
        oldraw[k]=href(media)
    art=read(d/'persona.json')
    tips=[]
    if g['volume']['tip']:
        a,b=g['volume']['range_pct']
        tips.append(f'按不同截面估算，衣身右前宽度比意向多 {a:.1f}% 至 {b:.1f}%。需复核侧面纵深。')
    if any(min(x['checks_mm']) < -metrics['tolerance_mm'] for x in metrics['rings']):
        tips.append('浅色翅膀边缘会影响轮廓测量，头侧固定位置需看三维截面。')
    if key=='dew-wide':
        older=read(ROOT/'jobs/web18-dew/turn/gate.json')['reserve']
        fields['previous']=min(x['margin_mm'] for x in older['rings'] if x['group']=='body')
        tips.insert(0,f'衣身最小投影余量由 {fields["previous"]:+.2f} mm 变为 {fields["body"]:+.2f} mm。头侧一处仍接近边界。')
    if not tips:tips.append('四张图与上轮逐张相同。右前 45° 意向单独保留，便于检查转到斜侧后的真实体量。')
    return dict(id=key,title=h['title'],copy=TITLES[key],zones=NEAR[key],wish=read(d/'role.json')['wish'],
        story=art['story'],notes=tips,hero=shapes['intent45'],source=shapes,files=rec,identical=h['identical_to_baseline'],
        folder=href(location)+'/',kit=href(location/'four.zip'),manifest=href(location/'handoff.json'),
        inp=href(location/'gate.json'),tilt=[views[i]['profile']['tilt'] for i in ('left','right')],
        margins=fields,obliqueRange=g['volume']['range_pct'],service=h['service'],
        old=oldraw,shell=shell_views(gallery,read(gallery/'local.json')),
        previous={k:href(gallery/('input-'+k+'.png')) for k in ORDER[:4]}|{'intent45':shapes['intent45']},
        control=BASELINE['controls'][old]['stats'],new=recent)

def write_cases(selected):
    cases=[row(key,selected) for key in TITLES]
    atomic(PAGE/'cases.js','window.S18 = '+json.dumps(cases,ensure_ascii=False,indent=1)+';\n')
    print([(c['id'],c['new'] is not None) for c in cases])

if __name__=='__main__':
    from contours import BASE, safe_id
    write_cases(BASE/safe_id(sys.argv[1]))
