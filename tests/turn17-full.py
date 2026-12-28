"""Live smoke test, isolated from the user's jobs and wardrobe; no new inference or print."""
import os,sys,json,tempfile,zipfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['S17_CPU_ONLY']='1'
import produce,flow17,workshop as desktop
from studio.common import ROOT,digest,read,dump
from studio import turn_jobs,intent_window
from studio.turn_release import DEST

def smoke():
    review=Path(os.environ.get('DESKBOT_REVIEW_ROOT',ROOT)).resolve()
    with tempfile.TemporaryDirectory(dir=ROOT/'runs',prefix='s17-smoke-') as tmp:
        stage=Path(tmp)
        with patch.object(flow17,'ROOT',stage),patch.object(produce,'ROOT',stage):
            d=produce.draft('verify-new','试验小牛','把第一只牛角包留给你。',rounded=True,folds=True)
            desktop.store_picture(d,'oblique',ROOT/'drawing/17/volume/calf-b/raw.png')
            assert intent_window.review_job(d)['passed']
            desktop.store_picture(d,'sheet',ROOT/'drawing/17/reserve/seat-c/sheet.png')
            assert desktop.phase(d)=='unchecked'
            produce.preflight(d)
            assert desktop.phase(d)=='ready'
            src=review/'runs/ember-fold-turn/four/raw.glb'
            with patch.object(flow17.frozen,'infer',side_effect=AssertionError('Unexpected local inference')):
                # Replay the archived fitting comparison on its own historical mesh.
                # The default external path is exercised by drawing/18/replay.py.
                ans=produce.build(d.name,'archive17',no_render=True,external=src)
            assert ans['passed'] and ans['rendered'] is False
            assert desktop.phase(d)=='complete' and desktop.locked(d)
            m=read(ROOT/ans['folder']/'manifest.json')
            assert m['identity']['layout']==read(d/'placement.json')['selected']
            baseline=read(review/'jobs/ember-crest/result.json')['parts']
            older=read(review/'jobs/ember-fold/result.json')['parts']
            assert read(stage/'runs/verify-new-turn/contour/four/shell/manifest.json')['sha256']==older
            assert ans['selection']['selected']=='crown'
            assert all(ans['selection']['upper_check']['tests'].values())
            assert all(baseline[k]==v for k,v in older.items() if not k.startswith('head_'))
            assert m['sha256']==baseline
            assert read(d/'turn/gate.json')['folds']['passed']
            assert read(d/'precheck/projection-audit.json')['folds']['passed']
            assert read(ROOT/ans['folder']/'projection-audit.json')['folds']['passed']
            assert read(d/'set.json')['role']['title']=='试验小牛'
            assert read(d/'started.json')['external_sha256']==digest(src)
            assert read(d/'precheck/projection-audit.json')['holdout']['true_held_out'] is None
            with zipfile.ZipFile(d/ans['package']['file']) as z:
                assert z.testzip() is None and not any(v.endswith('.blend') for v in z.namelist())
                assert json.loads(z.read('review/assembly/manifest.json'))['printer']['layer_mm']==.12
                assert sum(k.endswith('.3mf') for k in z.namelist())==4
            try:desktop.store_picture(d,'sheet',ROOT/'drawing/17/cases/sprig-b/sheet.png')
            except ValueError:pass
            else:raise ValueError('Published job mutable')
            dump(stage/'runs/demo.json',dict(passed=True))
            print('Fresh job through imported GLB, all eight STL hashes, placement and ZIP passed.',flush=True)
if __name__=='__main__':smoke()
