"""Assemble the local S17 case review. Validate all images, parts and files from source.
No printer connection, user database or external service.
"""
from pathlib import Path
import sys,zipfile,shutil,hashlib,json,re,os
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]))
from studio.common import ROOT,read,digest,atomic,dump,encode,safe_id,signature
from kit import archive,examine
from PIL import Image
import numpy as np
from wardrobe import begin,probe,signal,confirm,passport,sense
from paper07 import analyze
import run

def verify_movie(path,folder,settings):
    """Decode the delivered H.264 and compare it directly with source renders."""
    import cv2
    cap=cv2.VideoCapture(str(path))
    assert cap.isOpened() and abs(cap.get(cv2.CAP_PROP_FPS)-settings['fps'])<.001
    width=settings['resolution'];samples={};i=0
    try:
        while True:
            ok,image=cap.read()
            if not ok:break
            i+=1
            assert image.shape==(width,width,3)
            if i in [1,30,90,118,153,190,217,230]:
                source=cv2.imread(str(folder/('shot-%04d.png'%i)),cv2.IMREAD_COLOR)
                assert source is not None and source.shape==image.shape
                delta=float(cv2.absdiff(source,image).mean())
                samples[str(i)]=round(delta,4)
                assert delta<6 and image.std()>15,(i,delta)
    finally:cap.release()
    assert i==settings['end']-settings['start']+1 and len(samples)==8
    return dict(sha256=digest(path),decoded=i,fps=settings['fps'],seconds=round(i/settings['fps'],4),source_mean_abs_8bit=samples)

def recall(a,b):
    # Deliberately synthetic data. No device sampling and no registration on disk.
    rng=np.random.default_rng(77411)
    def take(dx=0,dy=0,stable=1):
        xyz=rng.integers(-1,2,size=(60,3))+[80+dx,-14+dy,21]
        return sense.frame('demo-only','simulation',np.arange(60)*50,xyz,[stable]*60)
    state=begin(take());old=state['shared_memory']
    assert a['id']!=b['id']
    assert probe(state,take())['status']=='empty'
    assert probe(state,take(96,0,0))['status']=='moving'
    assert probe(state,take(96))['status']=='new'
    confirm(state,a,[take(95+i) for i in range(3)],True)
    assert not signal(state,take(96))['switch']
    assert probe(state,take(0,108))['status']=='new'
    confirm(state,b,[take(0,107+i) for i in range(3)],True)
    arr=[]
    for label,capture in [(a,take(95)),(b,take(0,108)),(a,take(97))]:
        answer=signal(state,capture,paired=True)
        assert answer['switch'] and answer['set']==label['id'] and answer['role']==label['role']
        assert answer['shared_memory']==old
        arr.append({'id':answer['set'],'title':answer['role']['title']})
    return {'synthetic_only':True,'sensor_measured':False,'live_registration':False,'shared_memory_kept':True,
            'sets':arr,'moving_filtered':True,'confirmation_required':True,'complete':True}

def deliver(code='rain-09',finish=False):
    if not __debug__:raise RuntimeError('assertions required')
    job=ROOT/'jobs'/safe_id(code);res=read(job/'result.json')
    assert res['job']==code and res['rendered'] and not res['physical_verified']
    shell=ROOT/res['folder'];fo=shell.parent;root=fo.parent
    assert root==ROOT/'runs'/(code+'-fit')
    stage=job/'review';stage.mkdir(exist_ok=True)
    def copy(src,filename):
        if src.suffix=='.png':
            with Image.open(src) as pic:pic.verify()
        out=job/filename
        assert out.resolve().is_relative_to(job.resolve())
        out.parent.mkdir(exist_ok=True,parents=True)
        if not out.is_file() or digest(out)!=digest(src):
            shutil.copyfile(src,out)
        assert digest(src)==digest(out)
    srcdir=here/safe_id(read(job/'measured.json')['run'])
    assert code=='rain-09' and srcdir.name=='v17'
    assert res['artwork']==digest(srcdir/'sheet.png')==digest(job/'sheet.png')==digest(root/'sheet.png')
    run.verify()
    m=read(shell/'manifest.json');info=read(shell/'scene_check.json')
    assert info['assembly_sha256']==digest(shell/'assembly.blend') and info['no_external_slider'] and info['alignment_ok'] and info['shell_object_match']
    assert info['socket_count']==m['identity']['layout']['count']==2 and not m['identity']['measured']
    assert res['parts']==m['sha256'] and all(digest(shell/'stl'/(k+'.stl'))==v for k,v in m['sha256'].items())
    assert m['sha256']==read(srcdir/'test-fit/four/shell/manifest.json')['sha256']
    assert m['projection_validated'] and m['mesh_audit'] and m['geometry_validated']
    assert read(job/'set.json')==passport(shell,read(job/'role.json'))
    recall_result=recall(read(job/'set.json'),read(ROOT/'jobs/rain-01/set.json'))
    dump(stage/'recall-simulated.json',recall_result)
    sig=read(root/'inputs.json')
    assert sig['four']==digest(root/'four.npz')==digest(srcdir/'check/four.npz')
    assert digest(srcdir/'check/four/raw.glb')==digest(fo/'raw.glb')
    frames=read(job/'precheck/paper.json');now=analyze(job/'sheet.png')
    assert not now['issues'] and all(frames[k]==v for k,v in now.items()) and frames['source_sha256']==res['artwork']
    provisional=read(job/'measured.json')
    assert provisional['sheet']==res['artwork'] and provisional['frame']==now
    assert provisional['projection']==read(fo/'fit.json')['comparison']
    assert provisional['screen']==read(fo/'optical-fit.json')
    record=read(job/'precheck/preflight.json')
    assert record['passed']
    names=['front','left','back','right']
    src=np.asarray(Image.open(job/'sheet.png').convert('RGB'))
    n=src.shape[0]//2
    for i,k in enumerate(names):
        inp=root/'views'/(k+'.png')
        assert digest(inp)==record['views'][k]['sha256']==digest(job/'precheck/views'/(k+'.png'))
        assert np.array_equal(np.asarray(Image.open(inp).convert('RGB')),src[(i//2)*n:(i//2+1)*n,(i%2)*n:(i%2+1)*n])
    for arm in ['one','four']:
        path=root/arm;meta=read(path/'raw.inference.json')
        assert meta['local'] and meta['glb_sha256']==digest(path/'raw.glb')==read(path/'fit.json')['source_sha256']
        assert meta['image_input']==sig[arm] and meta['view_names']==(names if arm=='four' else names[:1])
        for k in names+['hero']:copy(path/(k+'.png'),'review/'+arm+'-'+k+'.png')
        for k in ['fit.json','raw.inference.json']:copy(path/k,'review/'+arm+'-'+k)
    copy(fo/'raw.glb','review/hunyuan-original.glb')
    copy(shell/'assembly.blend','review/assembly.blend')
    gallery=['hero','clay','quarter','rear','brow','detail','explode','inside','interior']+names+['clay-'+k for k in names]
    for k in gallery:copy(shell/(k+'.png'),'review/'+k+'.png')
    for k in ['report','manifest','scene_check','surface-match','stress','fidelity','sight','crest','audit','parts']:
        copy(shell/(k+'.json'),'review/'+k+'.json')
    for k in ['slice.json','load.json']:copy(shell/'study/infill-8'/k,'review/'+k)
    from plate_check import check as check_plates
    check_plates(code)
    copy(root/'comparison.json','review/comparison.json');copy(fo/'optical-fit.json','review/optical-fit.json')
    proof=read(shell/'fidelity.json');sight=read(shell/'sight.json');report=read(shell/'report.json')
    assert sight['ok'] and proof['passed'] and report['geometry_ok'] and report['motion']['pass_clearance']
    assert all(c['collision_mm3']==0 for c in sight['passages'].values()) and m['base_io_extended']['collision_mm3']==0
    assert all(c['insertion']['collision_mm3']==0 for c in report['parts'].values())
    assert all(not x for x in report['motion']['sweep_intersection_mm3'])
    assert report['front']['continuous'] and not report['front']['through_slot']
    assert all(p['insertion_overlap_mm3']==0 and p['missing_mm3']==0 for p in report['front']['pockets'])
    sliced=read(stage/'slice.json')
    assert sliced['slice_ok'] and sliced['printer']['infill_pct']==8
    kitname=code+'-A1mini.zip'
    repeat=read(stage/'reslice.json')
    assert repeat['all_verified'] and repeat['kit_sha256']==digest(job/kitname)==res['package']['sha256']
    assert len(repeat['plates'])==len(sliced['projects'])==3
    for row,which in zip(repeat['plates'],sliced['projects']):
        assert row['project_sha256']==which['sha256'] and row['repeat_return_code']==0 and row['verified']
        assert row['original']['layers']==row['recheck']['layers'] and row['outer']['max_sample_distance_mm']<=.40
    with zipfile.ZipFile(job/kitname) as a:
        assert a.testzip() is None
        for key,sha in m['sha256'].items():assert hashlib.sha256(a.read('stl/'+key+'.stl')).hexdigest()==sha
        for q in sliced['projects']:assert hashlib.sha256(a.read('plates/'+q['project'])).hexdigest()==q['sha256']
        assert not any(l.lower().endswith('.gcode') for l in a.namelist())
        assert a.read('images/hero.png')==(stage/'hero.png').read_bytes()
        atomic(stage/'map.svg',a.read('images/map.svg'))
    # Preserve exact prompts and raw sheets for every comparison, including the failures.
    compare=[]
    for trial in sorted((q for q in here.glob('v*') if q.is_dir() and q.name[1:].isdigit()),key=lambda q:int(q.name[1:])):
        folder='drawings/'+trial.name+'/'
        if not (trial/'sheet.png').is_file():continue
        for k in ['prompt.txt','sheet.png','reference.json']:copy(trial/k,folder+k)
        frame=analyze(trial/'sheet.png');dump(job/folder/'paper.json',frame)
        entry={'id':trial.name,'hash':digest(trial/'sheet.png'),'paper':frame}
        if (trial/'feedback.json').is_file():
            facts=read(trial/'feedback.json')
            assert facts['sheet']==entry['hash'] and facts['model']==digest(trial/'check/four/raw.glb')
            entry['suggestions']=facts['suggestions']
            copy(trial/'feedback.json',folder+'feedback.json')
        if trial.name in ('v11','v12','v17'):
            loc={'v11':ROOT/'jobs/rain-08/review','v12':trial/'diagnostics/review','v17':stage}[trial.name]
            dest=trial/'test-fit/four/shell'
            prev=read(loc/'surface-distance.json')
            assert prev['raw_aligned_sha256']==digest(dest.parent/'aligned.npz')
            assert read(loc/'change.json')['parts']==read(dest/'manifest.json')['sha256']
            copy(loc/'surface-distance.json',folder+'surface-distance.json')
            copy(dest/'clay-front.png',folder+'clay-front.png')
            copy(dest/'sight.json',folder+'sight.json')
            entry['front_near_2mm']=prev['views']['front']['within_2mm']/prev['views']['front']['n']
            entry['front_distance_p90']=prev['views']['front']['p90_mm']
        if (trial/'check/legacy-measure.json').exists():copy(trial/'check/legacy-measure.json',folder+'legacy-measure.json')
        for key,srcPath in [('optical','check/four/optical-preview.json'),('fit','check/four/fit.json'),
             ('shell','test-fit/four/shell/fidelity.json'),('stress','test-fit/four/shell/stress.json'),('geom','test-fit/four/shell/report.json')]:
            if not (trial/srcPath).exists():continue
            copy(trial/srcPath,folder+key+'.json')
            q=read(trial/srcPath)
            if key=='fit':entry['reprojected']=q['comparison']['mean']
            if key=='stress':entry['thinnest']=min(a['min_mm'] for a in q.values())
            if key=='shell':entry.update(outline=q['target_to_assembly']['mean'],raw=q['raw_to_assembly_avg'])
            if key=='optical':entry.update(angle=q['tilt_fit_deg'],offset=q['center_y_offset_mm'],drive=q['drive_mm'])
            if key=='geom':entry['geometric']=q['geometry_ok']
        compare.append(entry)
    for k in ['original','input','mask','pose','support','preview']:copy(here/'plates'/(k+'.png'),'drawings/plates/'+k+'.png')
    copy(here/'plates/record.json','drawings/plates/record.json')
    copy(here/'plates/rows.json','drawings/plates/rows.json')
    dump(stage/'trials.json',compare)
    assert [rec['id'] for rec in compare]==['v%d'%i for i in range(1,19)]
    from changes import compute
    sources=[root/'masks.npz',fo/'raw_maps.npz',shell/'projection.npz']
    inputs={f.name:digest(f) for f in sources}
    if (not (job/'changes.html').exists() or not (stage/'surface-distance.json').exists()
        or not (stage/'change.json').exists() or read(stage/'change.json').get('files')!=inputs
        or read(stage/'change.json').get('parts')!=m['sha256']
        or any((job/'changes.html').stat().st_mtime<(here/f).stat().st_mtime for f in ['surface.py','changes.html','changes.py'])):
        compute(code)
    near=read(stage/'surface-distance.json')
    assert near['inputs']==inputs and near['raw_aligned_sha256']==digest(fo/'aligned.npz')
    reg=info['original_component_alignment']
    assert len(reg)>0 and all(a['max_error_mm']<.00005 for a in reg.values())
    video=(job/'assembly.mp4').exists()
    if finish:
        assert video
        motion=read(srcdir/'motion/motion-parameters.json')
        assert motion['scene_sha256']==info['assembly_sha256'] and motion['end']==230
        assert (job/'assembly.mp4').stat().st_size>100000
        copy(srcdir/'motion/motion-parameters.json','review/motion.json')
        checked=verify_movie(job/'assembly.mp4',srcdir/'motion',motion)
        dump(stage/'motion-check.json',checked)
        print('Movie',checked,flush=True)
    data=dict(case=code,tag=srcdir.name,plate=kitname,movie=video,hash=res['artwork'],
        preliminary_measurements_reproduced=True,physical_verified=False,magnet_measured=False,
        geometry_validated=True,projection_validated=True,plate_recheck=True,
        source=read(job/'reference.json'),trialCount=len(compare),rawPlane=read(fo/'optical-fit.json'),
        grams=sliced['total_grams'],seconds=sliced['total_seconds'],head=read(stage/'load.json')['head']['g'],
        finalist=[{k:q[k] for k in ['id','front_near_2mm','front_distance_p90','angle','drive','outline']} for q in compare if 'front_near_2mm' in q],
        comparison={arm:read(root/arm/'fit.json')['comparison'] for arm in ('one','four')},fidelity=proof,
        stats={'objects':len(reg),'vertices':sum(c['n'] for c in reg.values()),'error':max(c['max_error_mm'] for c in reg.values())},
        magnets=m['identity']['layout'],board=record['projected_diameter_mm'],dims=m['dimensions_mm'],wall=m['min_wall_sample_mm'],
        field=read(job/'set.json')['id'],gap=report['motion']['shell_to_shell_vertical_mm'],cone=sight['sight']['guaranteed_cone_half_deg'],
        renderHash=digest(stage/'assembly.blend'),packageHash=digest(job/kitname),digitalOnly=True,nearest=near['views'])
    dump(stage/'case.json',data)
    html=(here/'review.html').read_text(encoding='utf8').replace('/*PROJECT*/null',json.dumps(data,ensure_ascii=False).replace('<','\\u003c'))
    atomic(job/'index.html',html)
    assert digest(job/'concept.png')==digest(ROOT/'jobs/rain-05/B.png')
    for entry in compare:
        for source in read(job/'drawings'/entry['id']/'reference.json')['inputs']:
            p='concept.png' if source=='jobs/rain-05/B.png' else source.replace('drawing/07/','drawings/')
            assert digest(ROOT/source)==digest(job/p)
    import subprocess
    subprocess.run(['node',str(here/'test_review.cjs'),code],cwd=ROOT,check=True)
    print('Review',job/'index.html',data['stats'],data['gap'],len(compare),flush=True)
    if not finish:return
    files=['index.html','workbench.html','changes.html','role.json','set.json','S17.png','S17-input.png','S17-mask.png','S17-keep.png','paper-07.json',
     'measured.json','reference.json',
     'concept.png','concept-prompt.txt','sheet.png','sheet-prompt.txt','views-brief.txt','assembly.mp4',kitname,'result.json','READ-ME.md']
    mapping={k:job/k for k in files}
    for sub in ['review','drawings','precheck']:
        mapping.update({p.relative_to(job).as_posix():p for p in (job/sub).rglob('*') if p.is_file() and p.suffix not in ('.npz','.tmp')})
    output=ROOT/'release'/'S17-Rain-17-Full.zip'
    details=archive(output,mapping)
    dump(job/'release-check.json',details)
    print('Archive',output,len(mapping),digest(output),flush=True)

if __name__=='__main__':deliver(finish='--final' in sys.argv)
