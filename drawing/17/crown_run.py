"""Compare the optional upper seam on a byte-identical, already generated candidate.

Use normal desktop drawing admission, a verified GLB import and the rechecked
placement snapshot. This is a second engineering option for the SAME artwork.
No model generation, device identification or remote calls.
"""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
os.environ.update(S17_CPU_ONLY='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='4')
import flow17,produce,workshop
from studio.common import ROOT,read,dump,digest,atomic
from studio import intent_window,turn_jobs,turn_release
from studio.turn_shop import inspect_result
KEY='ember-crest'

def start():
    parent=ROOT/'jobs/ember-fold'
    before=ROOT/'runs/ember-fold-turn'
    saved=read(parent/'result.json')
    assert saved['passed'] and saved['parts']==inspect_result(before/'contour','four')['sha256']
    assert flow17.origin(before,'four',False)=='local'
    d=ROOT/'jobs'/KEY
    if not d.exists():
        role=read(parent/'role.json')
        d=produce.draft(KEY,'烤霞 · 三瓣酥 · 角纹版',role['wish'],role['story'],rounded=True,folds=True)
        new=read(d/'role.json')
        for k in ('voice','phrase','expression','life'):new[k]=role[k]
        dump(d/'role.json',new)
        produce.brief(d)
        atomic(d/'persona.json',(parent/'persona.json').read_bytes())
        workshop.store_picture(d,'oblique',parent/'oblique.png')
        assert intent_window.review_job(d)['passed'] and turn_jobs.approved_intent(d)
        workshop.store_picture(d,'sheet',parent/'sheet.png')
    assert digest(d/'oblique.png')==digest(parent/'oblique.png')
    assert digest(d/'sheet.png')==digest(parent/'sheet.png')
    if (d/'result.json').exists():raise ValueError('该试制版本已封存。')
    produce.preflight(d)
    assert read(d/'turn/gate.json')['folds']['passed']
    original=before/'four/raw.glb'
    assert digest(original)==read(before/'four/raw.inference.json')['glb_sha256']
    assert read(d/'turn/measure/inputs.json')==read(before/'inputs.json')
    rec=flow17.execute(KEY,action='model',external=original)
    assert rec['passed'] and rec['submitted']==digest(original) and rec['folds']['passed']
    job=ROOT/'runs'/(KEY+'-turn')
    assert digest(job/'four/aligned.npz')==digest(before/'four/aligned.npz')
    with turn_release.plan(d,job,False):
        winner,reps=turn_release.compare(job,'auto')
        assert reps['variants']['contour']['passed']
        assert inspect_result(job/'contour','four')['sha256']==saved['parts']
        assert winner==job/'crown' and reps['upper_check']['accepted']
        assert inspect_result(winner,'four')['sha256']==inspect_result(before/'crown','four')['sha256']
        assert not (winner/'four/shell/repair.json').exists()
        if not (winner/'four/shell/slice.json').exists():turn_release.slice_set(winner)
        sl,checks=turn_release.plate_check(winner/'four/shell',turn_release.spec())
        print('selected',reps['selected'],reps['upper_check']['after']['combined'],'grams',sl['total_grams'],'seconds',sl['total_seconds'])
        dump(d/'controlled-replay.json',dict(source='ember-fold',same_images=True,same_original=True,independent_character=False,
            reference_zip=saved['package']['sha256'],inference=read(before/'four/raw.inference.json'),
            source_glb=digest(original),baseline=saved['parts'],variants=reps,hardware_tested=False))
if __name__=='__main__':start()
