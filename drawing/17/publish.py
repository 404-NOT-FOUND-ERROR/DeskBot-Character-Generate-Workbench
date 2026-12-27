"""Assemble an offline review page from read-back measurements. Run from this repository."""
import sys,json,os,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from studio.common import ROOT,read,atomic,dump,signature,digest
from studio.turnaround import BASE, ORDER, LABEL, LIMITS
from studio.turn_evidence import diagonal,side_room,profile_deviation
from studio.turn_jobs import IMPORTS
from studio.turn_release import DEST,inspect_scene,stats,plate_check,spec

EXTRA='ember-halo'
ROLL='ember-roll'
FOLD='ember-fold'
CREST='ember-crest'
LIVE=(EXTRA,ROLL,FOLD,CREST)
VOL=BASE/'volume'
def folder(code):
    return ROOT/'jobs'/code if code in LIVE else DEST/code
def work(code):
    return ROOT/'runs'/((code+'-turn') if code in LIVE else 'turn-'+code)

def url(path):
    if not path.is_file():raise FileNotFoundError(path)
    return os.path.relpath(path,BASE).replace('\\','/')

def media(path,name):
    """No illustrative substitute. Keep an exact byte-for-byte copy in the public view."""
    dest=BASE/'media'/name
    if not dest.is_file() or digest(path)!=digest(dest):
        atomic(dest,path.read_bytes())
    assert digest(path)==digest(dest)
    return url(dest)

def row(d):
    req=read(d/'request.json');stamp=read(d/'generation.json')
    assert digest(d/'sheet.png')==stamp['sheet'] and stamp['request']==digest(d/'request.json')
    for name,h in stamp['refs'].items():assert digest(ROOT/name)==h
    src=d/'audit';r=read(src/'gate.json');t=r.get('turn',{})
    if t:assert t['sha256']==stamp['sheet']
    a=dict(id=d.name,role=req['role'],phase=req['stage'],accepted=r['passed'],errors=r['errors'],
           sheet=url(d/'sheet.png'),brief=url(d/'request.json'),raw=url(src/'gate.json'),
           refs=[url(ROOT/q) for q in req['refs']],sha=stamp['sheet'])
    if (src/'underlay.png').exists():
        assert digest(src/'underlay.png')==read(src/'underlay.json')['sha256']
        a['guide']=url(src/'underlay.png')
    if r['passed']:
        dst=src/r['output']; assert digest(dst)==r['ready']
        a.update(roll=side_room(dst),estimate=diagonal(dst,src/'intent-proof.png'),candidate=url(dst))
    return a

def volume_trials():
    from studio.turn_jobs import current
    live=folder(EXTRA)
    assert current(live,True)['passed']
    assert digest(live/'oblique.png')==digest(VOL/'calf-b/raw.png')
    assert digest(live/'turn/intent-proof.png')==digest(VOL/'calf-b/intent.png')
    history=[]
    for tag in ('calf-a','calf-b','plate-a','plate-b','plate-c','plate-d','plate-e'):
        d=VOL/tag
        req=read(d/'request.json')
        assert req['id']==tag and req['job']==EXTRA
        p=d/('strict.json' if tag=='plate-b' else 'report.json')
        r=read(p)
        proof=r.get('turn',r)
        assert digest(d/'raw.png')==proof['sha256']
        refs=[url(ROOT/q) for q in req['refs']]
        checks=dict(id=tag,job=EXTRA,raw=proof['sha256'],request=digest(d/'request.json'),report=digest(p),
            refs={q:digest(ROOT/q) for q in req['refs']},accepted=r['passed'])
        seal=d/'evidence.json'
        if seal.is_file():assert read(seal)==checks
        else:dump(seal,checks)
        if req['stage']=='intent':continue
        accepted=tag=='plate-e'
        assert accepted==r['passed']
        ref=dict(id=EXTRA if accepted else 'halo-'+tag[-1],role='halo',phase='volume',
            accepted=accepted,errors=r['errors'],sheet=url(d/'raw.png'),brief=url(d/'request.json'),
            raw=url(p),refs=refs,sha=checks['raw'],volume=r.get('volume'))
        if (d/'underlay.png').exists():ref['guide']=url(d/'underlay.png')
        if accepted:
            registered=live/'turn'/r['output']
            assert digest(live/'sheet.png')==checks['raw'] and digest(registered)==r['ready']
            ref.update(roll=r['depth_observation'],estimate=r['perspective_warning'],
                candidate=media(registered,EXTRA+'/registered.png'))
        history.append(ref)
    return history

def seat_trials():
    from studio.turn_jobs import current,redraw_input
    base=BASE/'reserve'
    previous=ROOT/'jobs/ember-ear-fit'
    assert not current(previous,True)['passed']
    assert digest(redraw_input(previous)[0])==digest(base/'basis/underlay.png')
    assert read(base/'basis/previous.json')==read(previous/'turn/gate.json')
    result=[]
    for a,code in [('seat-a','sizing-a'),('seat-b',ROLL),('seat-c',FOLD)]:
        d=base/a
        original=read(d/'request.json')
        passed=code in LIVE
        report=d/('report.json' if passed else 'audit/gate.json')
        r=read(report)
        assert r['passed']==passed and original['id']==a and original['stage']=='four'
        assert r['turn']['sha256']==digest(d/'sheet.png')
        refs={f:digest(ROOT/f) for f in original['refs']}
        for f,h in refs.items():
            assert read((ROOT/f).with_name('underlay.json'))['sha256']==h
        entry=dict(id=code,role='seats',phase='reserve',accepted=passed,errors=r['errors'],
            sheet=url(d/'sheet.png'),brief=url(d/'request.json'),raw=url(report),
            refs=[url(ROOT/f) for f in refs],sha=digest(d/'sheet.png'),volume=r.get('volume'))
        if passed:
            live=folder(code)
            assert current(live,True)['passed'] and r['reserve']['passed'] and r['volume']['passed']
            assert digest(live/'sheet.png')==entry['sha']
            assert digest(live/'turn'/r['output'])==r['ready']
            assert read(live/'turn/gate.json')==r
            entry.update(roll=r['depth_observation'],estimate=r['perspective_warning'],
                         candidate=media(live/'turn'/r['output'],code+'/registered.png'))
        proof=dict(id=code,raw=entry['sha'],refs=refs,request=digest(d/'request.json'),report=digest(report))
        seal=d/'evidence.json'
        if seal.exists():assert proof==read(seal)
        else:dump(seal,proof)
        result.append(entry)
    return result

def trial(code,sub='four'):
    p=work(code)/sub
    data=read(p/'projection-audit.json')
    assert data['submitted']==digest(p/'raw.glb') and data['registered']==digest(p/'aligned.npz')
    reason='；'.join(data['errors']);stage='原模退回' if not data['passed'] else '原模通过'
    # Label failed shell trials independently of the approved raw generator output.
    if (p/'shell/manifest.json').is_file():
        m=read(p/'shell/manifest.json')
        if not m['geometry_validated'] and 'min_wall_sample_mm' in m:
            stage='装配退回'
            reason=f"最薄对壁采样 {m['min_wall_sample_mm']:.3f} mm，未放行。"
        if (folder(code)/'result.json').exists() and sub=='four' and read(folder(code)/'result.json')['passed']:
            stage='已试切';reason=''
    info=dict(id=code,arm=sub,stage=stage,passed=data['passed'],mean=data['mean'],oblique=data['holdout']['oblique_iou'],
              measure=profile_deviation(data),angle=(data['optical'] or {}).get('tilt_fit_deg'),reason=reason,
              audit=media(p/'projection-audit.json',code+'/'+sub.replace('/','-')+'-trace.json'))
    if (p/'intent45.png').exists():
        info.update(photo=media(p/'intent45.png',code+'/'+sub.replace('/','-')+'-45.png'))
    return info

def comparisons(r):
    keep=['mean','min_part','worst','max_p95_mm','holdout','orthos','optical','arm','submitted','stage','advice','topology']
    return {k:r[k] for k in keep}

def pick(code,profile):
    out=folder(code)
    review=out/'turn' if code in LIVE else BASE/'cases'/code/'audit'
    v=read(out/'result.json');sh=ROOT/v['folder']; p=sh.parents[1]
    src=work(code)
    decision=v['selection'];item=decision['variants'][decision['selected']]
    assert stats(p)==item
    assert digest(p/'four/raw.glb')==digest(src/'four/raw.glb')
    assert digest(out/v['package']['file'])==v['package']['sha256']
    g=read(review/'gate.json');t=g['turn']
    assert g['passed'] and g['source']==v['artwork'] and g['ready']==digest(p/'sheet.png')
    assert g['hero_sha256']==digest(src/'concept.png')==digest(p/'concept.png')
    shd=sh/'display';seal=inspect_scene(sh,False)
    views={k:media(shd/(k+'.png'),code+'/'+k+'.png') for k in ('cover','hero','clay','front','side','mirror','back','rear','explode','inside','interior','clay-intent45','intent45','clay-front','clay-side','clay-back')}
    views['map']=media(out/'map.svg',code+'/map.svg')
    photo=VOL/'calf-b/intent.png' if code in LIVE else ROOT/'drawing/16/art'/(code.split('-')[0]+'.png')
    views['intent']=url(photo)
    assert digest(photo)==g['hero_sha256']
    views['angles']={k:media(p/'views'/(k+'.png'),code+'/input-'+k+'.png') for k in ORDER}
    views['raw']=media(src/'four/intent45.png',code+'/four-45.png')
    views['rawAngles']={k:media(src/'four'/(k+'.png'),code+'/raw-'+k+'.png') for k in ORDER}
    m=read(sh/'manifest.json');cert=read(sh/'report.json');sight=read(sh/'sight.json')
    sl,_=plate_check(sh,profile);load=read(sh/'load.json')
    move=cert['motion']
    assert move['pass_clearance'] and sight['ok'] and cert['geometry_ok']
    posture=t['post']
    guards=dict(angles=[t['views'][k]['profile']['tilt'] for k in ('left','right')],
        gap=[e['gap_mm'] for e in t['views'].values()],height=[e['body_height_mm'] for e in t['views'].values()],
        opposed=g['secondary']['match'],screen=posture['window']['size_mm'],center=posture['center_mm'],
        core=min(r['core_pct'] for r in posture['views'].values()),probes=posture['probes'],
        target=g['identity']['points'],scale=[t['registration'][s+'_scale'] for s in ('head','body')])
    detail=dict(magnet=m['identity']['layout']['points'],dims=m['dimensions_mm'],wall=m['min_wall_sample_mm'],
        seam=move['shell_to_shell_vertical_mm'],motion=min(move[k] for k in ['shell_to_shell_vertical_mm',
                      'head_shell_vs_body_core_vertical_mm','body_shell_vs_head_core_vertical_mm']),
        ports=sight['passages']|dict(base=m['base_io_extended']),head=load['head']['g'],body=load['body']['g'],
        print=sl['total_grams'],seconds=sl['total_seconds'],pieces=len(m['sha256']),dials=len(read(shd/'scene_check.json')['original_component_alignment']),
        plates=[dict(file=j['project'],g=j['grams'],seconds=j['seconds'],sha=j['sha256']) for j in sl['projects']])
    files=dict(blend=url(shd/'assembly.blend'),kit=url(out/v['package']['file']),sha=v['package']['sha256'],
        assembly=media(sh/'projection-audit.json',code+'/assembly.json'),
        checks=media(sh/'report.json',code+'/checks.json'),sight=media(sh/'sight.json',code+'/access.json'),
        choice=media(src/'selection.json',code+'/selection.json'),stl=url(sh/'stl'/'head_front.stl'),
        set=url(out/'set.json'),raw=url(src/'four/raw.glb'))
    media(out/'set.json',code+'/set.json')
    alt=sh/'preview-accent'
    if code in (EXTRA,ROLL) and (alt/'scene_check.json').is_file():
        inspect_scene(sh,False,td=alt,views='hero,intent45,front,side')
        assert read(alt/'color.json')['restored_accent']
        before=read(shd/'scene.json'); after=read(alt/'scene.json')
        def meshes(scene):
            return {q['id']:q['npz'] for q in scene['objects'] if q.get('npz')}
        assert meshes(before)==meshes(after)
        import numpy as np
        for mesh in meshes(before).values():
            with np.load(alt/mesh) as a,np.load(shd/mesh) as b:
                assert all(np.array_equal(a[k],b[k]) for k in ('v','f'))
        files['alt']=url(alt/'assembly.blend')
        views['enhanced']=media(alt/'intent45.png',code+'/enhanced.png')
        views['enhancedHero']=media(alt/'hero.png',code+'/enhanced-hero.png')
    from studio.turn_detail import study
    detail['relief']=study(p)
    rec=BASE/'media'/code/'local.json'
    dump(rec,detail['relief'])
    files['local']=url(rec)
    first=sh.parent/'experiments/baseline'
    if first.is_dir():
        b=read(first/'manifest.json')
        repair=read(sh/'repair.json')
        assert b['sha256']==repair['original'] and not b['geometry_validated']
        detail['repair']=dict(old=b['min_wall_sample_mm'],radius=repair['radius_mm'],
            delta=read(sh/'delta.json')['changed_mm2'],record=media(sh/'repair.json',code+'/repair.json'),
            history=media(first/'manifest.json',code+'/baseline.json'))
    return dict(id=code,title=m['title'],role=read(out/'set.json')['role'],media=views,guard=guards,detail=detail,
        decision=decision,files=files,raw=comparisons(read(src/'four/projection-audit.json')),
        final=comparisons(read(sh/'projection-audit.json')))

def publish(selected):
    cases=[row(d) for d in sorted((BASE/'cases').iterdir()) if d.is_dir() and (d/'generation.json').exists()]
    if EXTRA in selected:cases.extend(volume_trials())
    if ROLL in selected:cases.extend(seat_trials())
    from studio.turn_reserve import check as support
    for a in cases:
        if not a['accepted']:continue
        x=support(BASE/a['candidate'])
        p=BASE/'media'/a['id']/'reserve.json'
        dump(p,x)
        a['seats']=dict(passed=x['passed'],margin=x['minimum_mm'],errors=x['errors'],full=url(p))
    records=[]
    for a in cases:
        p=work(a['id'])
        if not a['accepted']:
            assert not (p/'four/raw.glb').exists()
            continue
        for arm in ('four','one','pair/four'):
            if (p/arm/'projection-audit.json').exists():records.append(trial(a['id'],arm))
    profile=spec()
    models=[pick(k,profile) for k in selected]
    g=read(DEST/'gauge/calibration.json')
    data=dict(roles=models,cases=cases,records=records,thresholds=LIMITS,printer=profile['machine'],
        passed=sum(r['accepted'] for r in cases),shots=len(records)+sum(r['arm']=='pair/four' for r in records),
        coupon=dict(g=g['slice']['total_grams'],seconds=g['slice']['total_seconds'],
               link=url(DEST/'gauge/plates/00-calibration.3mf')))
    if FOLD in selected:
        v=pick(CREST,profile)
        old=next(r for r in models if r['id']==FOLD)
        assert v['decision']['selected']=='crown' and v['decision']['upper_check']['accepted']
        proof=read(folder(CREST)/'controlled-replay.json')
        assert proof['source_glb']==old['raw']['submitted']==v['raw']['submitted']
        assert proof['reference_zip']==old['files']['sha'] and v['detail']['magnet']==old['detail']['magnet']
        assert all(digest(BASE/v['media']['angles'][k])==digest(BASE/old['media']['angles'][k]) for k in ORDER)
        assert v['detail']['relief']['final']['passed']
        for k in ('sheet.png','oblique.png'):
            assert digest(folder(CREST)/k)==digest(folder(FOLD)/k)
        v['files']['replay']=media(folder(CREST)/'controlled-replay.json',CREST+'/controlled-replay.json')
        data['crest']=v
    text=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    atomic(BASE/'data.js','window.S17Review='+text.replace('<','\\u003c')+';\n')
    print('published',selected,len(cases),data['passed'],data['shots'],len(text))

if __name__=='__main__':
    publish(sys.argv[1:] or ['sprig-b','ember-g','dew-n','dew-i','dew-b',EXTRA,ROLL,FOLD])
