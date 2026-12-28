"""Repeat the public Ember build in a fresh desktop job, without network access."""
import argparse,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='4',S17_CPU_ONLY='1')
from studio.common import ROOT,read,digest,dump,safe_id,signature
from studio import intent_window,turn_jobs,web_geometry
import collection_plan
import produce,workshop,flow17,web_round

HERE=Path(__file__).resolve().parent

def repeat(src,code,*,render=True,compare=True):
    if not __debug__:raise RuntimeError('Enable assertions.')
    src=src.resolve(strict=True)
    model=read(HERE/'evidence/model.json')
    if digest(src) not in (model['source'],model['result']):
        raise ValueError('Use the geometry release or the corresponding unmodified textured download.')
    code=safe_id(code)
    d=ROOT/'jobs'/code
    job=ROOT/'runs'/(code+'-turn')
    if (d/'result.json').exists():
        raise ValueError('Pick an unused --code to retain this example.')
    if job.exists() and not d.exists():raise ValueError('Existing work folder')
    role,who,intent,sheet,_=web_round.reference('ember')
    if not d.exists():
        produce.draft(code,role['title'],role['wish'],role['story'],rounded=True,folds=True)
        dump(d/'role.json',read(d/'role.json')|role)
        dump(d/'persona.json',who)
        produce.brief(d)
    if any(read(d/'role.json').get(k)!=v for k,v in role.items()) or read(d/'persona.json')!=who:
        raise ValueError('This project already contains another wish.')
    for kind,path in [('oblique',intent),('sheet',sheet)]:
        saved=d/(kind+'.png')
        if not saved.exists():workshop.store_picture(d,kind,path)
        if digest(saved)!=digest(path):raise ValueError('Do not reuse a job with different art.')
        if kind=='oblique' and not turn_jobs.approved_intent(d):
            if not intent_window.review_job(d)['passed']:raise ValueError('Intent rejected')
    if not (d/'started.json').exists():
        produce.preflight(d)
        if workshop.phase(d)!='ready':raise ValueError('Review the four input drawings')
    dispatch=read(d/'precheck/dispatch.json')
    if dispatch['views']!=web_round.BASELINE['views']:raise ValueError('Input image mismatch')
    # The reproducible sample needs only its own two printed sockets. Never
    # export the maker's wardrobe, prior positions or sensor recordings.
    report=read(HERE/'evidence/bench.json')
    key=digest(d/'precheck/views/front.png')
    known=[dict(design=key[:16],points=collection_plan.norm_pair(report['field']))]
    selected=collection_plan.choose(key,known)
    if selected['points']!=report['field']:raise ValueError('Different magnet layout')
    record=dict(key=key,known=known,selected=selected,rules=digest(collection_plan.__file__),hardware_identity_verified=False)
    flow17.immutable(d/'placement.json',record)
    result=produce.build(code,'auto',external=src,no_render=not render)
    web_geometry.validate(job/'four',digest(src))
    assert not (job/'four/raw.inference.json').exists()
    assert digest(job/'four/raw.glb')==model['result']
    assert result['passed'] and not result['physical_verified'] and workshop.phase(d)=='complete'
    assert result['selection']['selected']=='surface'
    if compare and signature(result['parts'])!=report['stl']:
        raise ValueError('The eight parts differ from the published set. Compare both toolchains before printing.')
    return dict(panels=signature(result['parts']),case=code,closure=read(job/'surface/four/shell/seating.json')['passed'],
        joined=bool(read(job/'four/download.json')['weld']),geometry=digest(job/'four/raw.glb'),
        grams=result['grams'],seconds=result['seconds'],archive=result['package'])

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('glb',type=Path)
    cli.add_argument('--code',default='ember-18')
    cli.add_argument('--no-render',action='store_true',help='Skip the standard photography and Blender scene')
    args=cli.parse_args()
    print(repeat(args.glb,args.code,render=not args.no_render))
