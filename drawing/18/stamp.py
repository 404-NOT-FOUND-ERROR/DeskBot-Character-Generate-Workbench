"""Build the offline reader and the verified Ember trial kit. No credentials and no upload."""
from __future__ import annotations
import argparse, copy, html, json, re, shutil, zipfile
from pathlib import Path
from contours import *
from studio import turn_detail,magnet
from studio.turn_evidence import trace_page
from studio.loadcase import summary
from wardrobe import passport,begin,probe,confirm,signal,write_note
from studio.common import atomic
from shop_map import diagram
import kit,exhibit,web_round,fit_coupon,ink_receipt
from studio import turn_seating as seating

D=Path(__file__).resolve().parent
RELEASE=ROOT/'release/S17-18'
TAG='s17-ember-18'
NAME='Ember-S17-A1-mini.zip'
BASE_URL='https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/'+TAG+'/'
SOURCES={'front':'front','left':'left','back':'back','right':'right','intent45':'intent45'}
STILLS=tuple(exhibit.PHOTOS.split(','))
def copy_exact(src,dest):
    if not dest.exists() or digest(src)!=digest(dest):atomic(dest,src.read_bytes())
    if digest(src)!=digest(dest):raise ValueError('Copy mismatch '+dest.name)
def recall(profile):
    # No capture is ever written to a hardware registry.
    rng=np.random.default_rng(176543)
    def readout(inc=0,motion=False):
        n=60
        v=rng.integers(-1,2,size=(n,3))+[88+inc,-14,21]
        return magnet.stream_csv(magnet.csv_text(magnet.frame('standin','virtual',np.arange(n)*50,v,[0 if motion else 1]*n)))
    other=read(D.parent/'17/media/sprig-b/set.json')
    state=begin(readout())
    log=[]
    def record(name,actual,wanted):
        if actual!=wanted:raise ValueError(name)
        log.append(dict(case=name,observed=actual))
    record('bare_core',probe(state,readout())['status'],'empty')
    record('moving',probe(state,readout(110,True))['status'],'moving')
    record('unknown',probe(state,readout(110))['status'],'new')
    def denied(label,captures,ok=True):
        old=copy.deepcopy(state)
        try:confirm(state,profile,captures,ok)
        except ValueError:record(label,old==state,True);return
        raise ValueError('unexpected enrollment')
    denied('await_confirmation',[readout(110) for _ in range(3)],False)
    denied('independent_samples',[readout(110)]*3)
    denied('repeatability_required',[readout(k) for k in (110,188,144)])
    confirm(state,profile,[readout(k) for k in (110,111,109)],True)
    record('paired_check',signal(state,readout(110))['switch'],False)
    wear=signal(state,readout(110),True)
    record('ember_seen',wear['set'],profile['id'])
    message='我们给最后一瓣可颂留了座位。'
    for title,capture,pair in [('unconfirmed_note',readout(110),False),('unclear_note',readout(20),True)]:
        try:write_note(state,capture,pair,message)
        except ValueError:record(title,'companion_note' not in state,True)
        else:raise AssertionError('A note needs a confirmed set')
    record('ember_note',write_note(state,readout(110),True,message),message)
    record('collision_guard',probe(state,readout(20))['status'],'ambiguous')
    denied('duplicate_refused',[readout(110) for _ in range(3)])
    confirm(state,other,[readout(-120) for _ in range(3)],True)
    away=signal(state,readout(-119),True)
    record('second_outfit',away['set'],other['id'])
    record('sprig_can_read',away['note'],message)
    state=json.loads(json.dumps(state))
    again=signal(state,readout(109),True)
    record('return_after_restart',again['switch'] and again['role']==profile['role'] and again['set']==profile['id'],True)
    record('same_companion',again['shared_memory']==wear['shared_memory']==away['shared_memory'],True)
    record('same_message_after_restart',again['note'],message)
    write_note(state,readout(110),True,'')
    record('cleared',signal(state,readout(-120),True)['note'],'')
    return dict(tests=log,synthetic_only=True,hardware_tested=False,writes_to_real_collection=False)

def checks(job):
    work=WORK
    src=BASE/'four'
    sh=job/'four/shell'
    original=exhibit.original()
    raw=read(work/'web/file.json')
    evidence=read(work/'web/geometry.weld.json')
    if not (raw['handoff_sha256']==web_round.proof('ember-solid') and raw['weld']==evidence and
        evidence['source']==digest(original) and evidence['result']==digest(src/'raw.glb')==digest(job/'four/raw.glb')
        and evidence['identical_retained_ordered_triangles'] and evidence['watertight']
        and flow17.origin(BASE,'four',False)=='import' and not (src/'raw.inference.json').exists()):
        raise ValueError('外部原模与上传记录不一致。')
    if not (read(work/'turn/gate.json')['passed'] and digest(job/'input-proof.json')==digest(BASE/'input-proof.json')
        and digest(job/'four/aligned.npz')==digest(src/'aligned.npz')
        and digest(job/'placement.json')==digest(work/'placement.json')
        and raw['source']['sha256']==digest(src/'raw.glb')):raise ValueError('源文件记录发生变化。')
    if read(job/'recipe.json')['settings']!=RECIPES[job.name]:raise ValueError('工艺版本不一致。')
    measured=turn_release.stats(job)
    if measured!=read(job/'objective.json'):raise ValueError('筛选记录发生变化。')
    m=turn_shop.inspect_result(job,'four')
    spec=turn_shop.spec()
    sl,proof=turn_release.plate_check(sh,spec)
    if (len(sl['projects'])!=3 or len(proof)!=3 or abs(sum(q['grams'] for q in sl['projects'])-sl['total_grams'])>.05
        or sorted(p['name'] for j in sl['projects'] for v in j['plates'] for p in v['objects'])!=sorted(k+'.stl' for k in m['sha256'])):
        raise ValueError('试切件数量有误。')
    coupon,cs=fit_coupon.gauge(spec)
    for k,a in read(coupon/'parts.json').items():
        if k.startswith('pin_') and m['sha256'][k]!=a['sha256']:
            raise ValueError('Gauge pins differ from the actual parts.')
    loads=summary(sh)
    if not loads['estimated_only'] or loads['hardware_tested']:raise ValueError('错误的实测状态。')
    seated=seating.check(job)
    if not seated['passed'] or seated['stl']!=signature(m['sha256']):raise ValueError('下沉和合拢测试未通过。')
    base=read(BASE/'role.json'); persona=read(work/'persona.json')
    if set(persona)!={'story','personality'}:raise ValueError('角色小传不适用。')
    profile=passport(sh,base|persona|dict(profile_status='音色和表情为角色设计稿，安装后登记。'))
    demo=recall(profile)
    td=exhibit.fine(job)
    manifest=read(td/'scene_check.json')
    align=manifest['original_component_alignment']
    if not (len(align)==18 and max(q['max_error_mm'] for q in align.values())<.00005
        and manifest['socket_count']==2 and manifest['no_external_slider']
        and manifest['shell_object_match'] and manifest['alignment_ok']):raise ValueError('装配数据不符。')
    for folder in [src,sh]:
        trace_page(folder,read(folder/'projection-audit.json'),'网页原模经同坐标接缝合并。' if folder==src else '单色试制件的装配投影。')
    def values(folder):
        a=read(folder/'projection-audit.json')
        return dict(orthos=a['mean'],intent=a['holdout']['oblique_iou'],worst=a['worst'],
            tilt=(a['optical'] or {}).get('tilt_fit_deg'),views={k:v['iou'] for k,v in a['orthos'].items()})
    stats=values(src)
    report=read(sh/'report.json')
    sight=read(sh/'sight.json')
    if not (report['geometry_ok'] and report['motion']['pass_clearance'] and sight['ok'] and
            report['front']['continuous'] and len(report['front']['pockets'])==2):raise ValueError('装配复核未通过。')
    studies={}
    for k,folder in [('standard',BASE),('contour',BASE/'contour'),('crown',BASE/'crown')]+[(t,BASE/t) for t in RECIPES]:
        loc=folder/'four/shell'
        if not (loc/'manifest.json').is_file():continue
        if digest(folder/'four/raw.glb')!=evidence['result']:raise ValueError('同稿对照有不同来源。')
        test=read(loc/'manifest.json')
        if not test.get('geometry_validated') or not (loc/'projection-audit.json').exists():
            errors=read(loc/'report.json').get('errors',[]) if (loc/'report.json').is_file() else []
            if not errors:
                log=folder/'execution.jsonl'
                recent=[json.loads(row) for row in log.read_text(encoding='utf8').splitlines() if row.strip()] if log.exists() else []
                detail=next((r['error'] for r in reversed(recent) if r.get('error')),None)
                errors=[detail[:160] if detail and not re.search(r'[\\/]|[a-zA-Z]:',detail) else 'No complete, passing geometry and projection report.']
            studies[k]=dict(passed=False,errors=errors)
            continue
        info=turn_detail.study(folder)
        studies[k]=dict(passed=read(loc/'projection-audit.json')['passed'],visual=values(loc),
            min_sampled_wall=test['min_wall_sample_mm'],detail=info['comparison'],
            grooves=info['final'].get('response'),surface=signature(test['sha256']))
        if (loc/'seating.json').is_file():
            settled=read(loc/'seating.json')
            if settled['stl']==studies[k]['surface'] and settled['script']==seated['script']:
                studies[k]['seat_passed']=settled['passed']
                studies[k]['minimum_vertical_bound_mm']=min(min(p['vertical_bounds_mm'].values()) for p in settled['poses'])
    if not studies[job.name]['passed'] or studies[job.name]['surface']!=measured['parts']:
        raise ValueError('所选样件与验证记录不符。')
    tests=dict(selected=job.name,screen_tilt_deg=20.,variants=studies,
        approach='The selected form passed the fixed gates. Selection considered the two curls, the horn rings, the collar and the ear root in clay views.',
        shape_score='Silhouette overlap is not an estimate of assembly probability.',
        actual=measured,groove_method='Maximum deviation from a 5 mm chord over heights 18 to 26 mm, not a recess depth specification.')
    old=web_round.BASELINE['controls']['ember-crest']['stats']
    site=dict(id=profile['id'],source=evidence['source'],watertight=evidence['watertight'],faces=evidence['after']['faces'],
        variant=job.name,originalFaces=evidence['before']['faces'],old=dict(orthos=old['mean'],intent=old['oblique']),
        raw=stats,fit=values(sh),installed=measured['metrics']['raw'],wall=m['min_wall_sample_mm'],
        size=m['dimensions_mm'],motion=report['motion'],field=m['identity']['layout']['points'],
        faceRays=sight['rays']['tested'],gap=m['base_io_extended']['gap_mm'],clearances=sight['passages'],
        head=loads['head']['g'],stl=signature(m['sha256']),grams=sl['total_grams'],seconds=sl['total_seconds'],
        coupon=dict(grams=cs['total_grams'],seconds=cs['total_seconds']),parts=[dict(name=q['project'],
        grams=q['grams'],seconds=q['seconds'],hash=q['sha256']) for q in sl['projects']],
        keys=sum(v['n'] for v in align.values()),alignment=max(v['max_error_mm'] for v in align.values()),
        components=len(align),tests=len(demo['tests']),filament=spec['filament'],package_url=BASE_URL+NAME,
        seat=dict(lower=min(min(p['vertical_bounds_mm'].values()) for p in seated['poses']),
                  poses=[p['vertical_bounds_mm'] for p in seated['poses']],
                  rise=max(p['body_lift_test_mm'] for p in seated['poses']),
                  probe=seated['poses'][0]['extended_lift_probe'],
                  port=seated['orientation'],press_mm=.12,down=seated['poses'][0]['head_drop_test_mm']),
        hardware_verified=False,experimental=True)
    return locals()

def share_scene(td,proof,checked,library):
    """Retain the exact saved scene, resetting only Blender's file-browser history."""
    import sys, hashlib
    sys.path.insert(0,str(D.parent/'17'))
    try:
        from public_copy import Frames
    finally:
        sys.path.pop(0)
    codec=Frames(library)
    source=td/'assembly.blend'
    if digest(source)!=checked['assembly_sha256']:raise ValueError('Unverified input scene')
    original=source.read_bytes()
    public=codec.scene(original)
    before=b''.join(raw for _,raw in codec.split(original))
    after=b''.join(raw for _,raw in codec.split(public))
    normalized,count=re.subn(rb'(?i)[a-z]:[\\/]users[\\/][^\0\r\n]{1,400}(?=\0)',
                             lambda m:b'//'.ljust(len(m[0]),b'\0'),before)
    if normalized!=after or count>1 or re.search(rb'(?i)[a-z]:[\\/](users|deskbot)|file:/+',after):
        raise ValueError('Review public Blender paths')
    out=td/'publication'
    out.mkdir(exist_ok=True)
    dest=out/'assembly.blend'
    atomic(dest,public)
    scene=read(td/'scene.json')
    copy_exact(td/'scene.json',out/'scene.json')
    for obj in scene['objects']:
        if obj['kind'] in ('body','head','mag','pin'):
            file=Path(obj['npz'])
            if file.is_absolute() or '..' in file.parts or file.suffix!='.npz':raise ValueError(file)
            copy_exact(td/file,out/file)
    exhibit.blender(out,dest,ROOT/'tools/check_scene.py',[],'check.log')
    check=read(out/'scene_check.json')
    if check!={**checked,'assembly_sha256':digest(dest)}:raise ValueError('Scene or animation changed')
    dump(proof/'public-scene.json',dict(source=digest(source),public=digest(dest),
        normalized_sha256=hashlib.sha256(after).hexdigest(),reset_directories=count,
        change='File browser directory only',reopened=True,animation_frames=list(check['timeline'])))
    return dest,check

def stage(job,complete=True,library=None):
    q=checks(job)
    src=q['src'];sh=q['sh'];site=q['site']
    proof=D/'evidence'
    photos=D/'media'
    record=exhibit.photos(job)
    exhibit.original_color()
    for k in STILLS:copy_exact(sh/exhibit.GALLERY/(k+'.png'),photos/(k+'.png'))
    for k,name in SOURCES.items():
        copy_exact(src/(k+'.png'),photos/('raw-'+k+'.png'))
        copy_exact(sh/'studio18'/('clay-'+name+'.png'),photos/('clay-'+k+'.png'))
    previous=ROOT/'runs/ember-crest-turn/four/right.png'
    if previous.is_file():copy_exact(previous,photos/'old-raw-right.png')
    if not (photos/'old-raw-right.png').is_file():raise ValueError('Missing left profile for the archived control')
    copy_exact(sh/'studio18/inside.png',photos/'inside.png')
    copy_exact(sh/'studio18/interior.png',photos/'interior.png')
    copy_exact(BASE/'albedo/intent45.png',photos/'albedo-intent45.png')
    td=q['td']
    if not (td/'lighting.npz').exists():
        exhibit.blender(td,td/'assembly.blend',D/'lighting.py',[],'lighting.log')
    with np.load(td/'lighting.npz') as lighting:
        mesh=exhibit.carousel.write(td,photos/'mesh.js',lighting)
    exported,alignment=share_scene(td,proof,q['manifest'],library)
    dump(proof/'mesh.json',mesh)
    site['color'],pigment=ink_receipt.emit(sh,q['td'],photos,proof)
    site['color']['url']=BASE_URL+ink_receipt.NAME
    chart=photos/'map.svg'
    diagram(sh,chart)
    zh=chart.read_text(encoding='utf-8').replace('#1a615f','#526d82').replace('#dc6838','#ed3c22')
    atomic(chart,zh)
    en=zh
    for a,b in [('前片内侧    ·    从后往前看','Front halves · seen from behind'),('后片内侧    ·    从前往后看','Rear halves · seen from front'),
            ('头套 · 前片','Front of head'),('头套 · 后片','Back of head'),('衣身 · 前片','Front of body'),('衣身 · 后片','Back of body'),
            ('同编号成对，异极相向','Match numbers, opposite poles facing'),('销仅固定在后片，前片可拔开','Bond pins to rear halves only'),('内嵌识别磁铁','Recessed ID magnets')]:
        en=en.replace(a,b)
    atomic(photos/'map-en.svg',en)
    copy_exact(q['coupon']/'calibration.json',proof/'calibration.json')
    for k,v in [('seating',q['seated']),('model',q['evidence']),('bench',q['site']),('selection',q['tests']),('set',q['profile']),
     ('plate-audit',q['proof']),('recognition-simulation',q['demo']),('alignment',alignment),('photos',record)]:
        dump(proof/(k+'.json'),v)
    for part,folder in [('raw',src),('assembly',sh)]:
        for f in ['projection-review.html','projection-audit.json']:copy_exact(folder/f,proof/part/f)
    for f in ('audit','sight','report','stress','fidelity','load','slice','native-retry','parts','repair','delta'):
        if (sh/(f+'.json')).exists():copy_exact(sh/(f+'.json'),proof/'assembly'/(f+'.json'))
        elif f=='native-retry':dump(proof/'assembly'/('native-retry.json'),[])
        elif (proof/'assembly'/(f+'.json')).exists():raise ValueError('Unrelated evidence '+f)
    dump(proof/'assembly/manifest.json',q['m']|dict(printer=q['spec'],source_manifest=digest(sh/'manifest.json')))
    copy_exact(job/'recipe.json',proof/'recipe.json')
    copy_exact(job/'input-proof.json',proof/'input-proof.json')
    copy_exact(WORK/'turn/gate.json',proof/'drawing.json')
    copy_exact(src/'fit.json',proof/'raw/fit.json')
    copy_exact(q['td']/'color.json',proof/'paint.json')
    # The failed diagnostic stays distinct from the repeat on an unchanged
    # position-only mesh. It is not used to grant production readiness.
    first=web_round.paths('ember')[1]/'four/projection-audit.json'
    if first.exists() and read(first)['submitted']==q['evidence']['source']:
        copy_exact(first,proof/'raw/before-weld.json')
    def data(local):
        return 'window.EMBER='+json.dumps({**site,'kit':local},ensure_ascii=False,indent=1)+';\n'
    atomic(D/'data.js',data(False))
    if not complete:return
    contents={}
    def add(rel,path):
        if rel in contents:raise ValueError(rel)
        contents[rel]=path
    for f in ['index.html','work.css','work.js','turntable.js']:
        add(f,D/f)
    add('data.js',data(True).encode())
    for d in [photos,proof,D/'inputs/web18-ember']:
        for f in d.rglob('*'):
            if f.is_file() and f.suffix in ('.png','.svg','.js','.json','.html','.zip'):
                add(f.relative_to(D).as_posix(),f)
    for f in ['three.min.js','THREE-LICENSE.txt']:add('vendor/'+f,ROOT/'web/vendor'/f)
    for f in ['four-45.png','raw-front.png','raw-left.png','raw-back.png']:
        add('media/old-'+f,D.parent/'17/media/ember-crest'/f)
    add('media/sprig.png',D.parent/'17/media/sprig-b/intent45.png')
    add('set.json',proof/'set.json')
    add('assembly.blend',exported)
    add('optional/'+ink_receipt.NAME,pigment)
    add('trial/00-calibration.3mf',q['coupon']/'plates'/q['cs']['projects'][0]['project'])
    add('trial/calibration.json',q['coupon']/'calibration.json')
    for f,h in q['m']['sha256'].items():
        p=sh/'stl'/(f+'.stl')
        if digest(p)!=h:raise ValueError(f)
        add('stl/'+p.name,p)
    for j in q['sl']['projects']:add('plates/'+j['project'],sh/'plates'/j['project'])
    root=RELEASE/job.name
    for name,f in contents.items():
        dst=root/'Ember-S17'/name
        if isinstance(f,bytes):atomic(dst,f)
        else:copy_exact(f,dst)
    pkg=kit.archive(root/NAME,contents)
    dump(root/'record.json',dict(zip=pkg,ready_for='physical trial',production=False,report=site))
    print(pkg,flush=True)
    return root/NAME
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('variant',choices=tuple(RECIPES))
    parser.add_argument('--media-only',action='store_true')
    parser.add_argument('--libzstd',type=Path,required=True,help='Path to libzstd for the public .blend')
    opts=parser.parse_args()
    if not __debug__:raise ValueError('Use Python with assertions enabled')
    stage(BASE/opts.variant,not opts.media_only,opts.libzstd)
