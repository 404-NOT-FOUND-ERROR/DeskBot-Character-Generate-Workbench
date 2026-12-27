"""Exercise the supplied desktop entry points with the actual artwork, without inference."""
from pathlib import Path
import os,sys,tempfile,unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['S17_CPU_ONLY']='1'
from studio.common import ROOT,TEMP,digest,read,dump,atomic
from studio import intent_window as intent,turn_jobs as tj,turn_identity as ti
import workshop as w,flow17 as f,produce as pr

def pic(name):
    return ROOT/'drawing/17/cases'/name/'sheet.png'
def hero(key):
    return ROOT/'drawing/16/raw'/(key+'16b.png')

class Turn(unittest.TestCase):
    def test_local_upgrade_never_excuses_a_global_regression(self):
        from studio import turn_crown as c
        from studio.turn_release import stats
        from copy import deepcopy
        root=ROOT/'runs/ember-crest-turn'
        left,right=root/'contour',root/'crown'
        if (right/'four/shell/projection.npz').exists():
            c.compatible(left,right)
            a,b=stats(left),stats(right)
            src,dst=c.inspect(left),c.inspect(right)
        else:
            # A checkout has the measured fields and part digests. The full
            # workshop additionally checks its live depth maps and meshes.
            evidence=ti.BASE/'media/ember-crest'
            report=read(evidence/'selection.json')
            a,b=[report['variants'][k] for k in ('contour','crown')]
            src,dst=[report['upper_check'][k] for k in ('before','after')]
            old,new=[read(ti.BASE/'media'/code/'set.json')['parts'] for code in ('ember-fold','ember-crest')]
            self.assertEqual({k for k in old if old[k]!=new[k]},{'head_front','head_back'})
            self.assertEqual(a['raw'],b['raw'])
        result=c.compare(a,b,src,dst)
        self.assertTrue(result['accepted'])
        for criterion in ('oblique','raw','ortho','body'):
            broken=deepcopy(b)
            broken['metrics'][criterion]=a['metrics'][criterion]-.005
            self.assertFalse(c.compare(a,broken,src,dst)['accepted'])
        for k in ('a','b','middle','upper','side'):
            weaker=deepcopy(dst)
            weaker[k]['within_one']=src[k]['within_one']-.02
            self.assertFalse(c.compare(a,b,src,weaker)['accepted'])
        missing=deepcopy(dst);missing['a']['coverage']=.95
        self.assertFalse(c.compare(a,b,src,missing)['accepted'])
        self.assertFalse(c.useful(dst))
        with self.assertRaises(ValueError):c.compare(a,dict(b,passed=False),src,dst)
        with self.assertRaises(ValueError):c.compare(a,b,src,dict(dst,raw_sha256='wrong'))
        with self.assertRaises(RuntimeError):
            with c.fitted():
                self.assertIs(c.V.use_offset,c.query)
                raise RuntimeError('simulate interrupted trial')
        self.assertIs(c.V.use_offset,c.original)
        self.assertIs(c.fit.make_shell.carrier,c.fit.previous)

    def test_center_folds(self):
        from studio.turn_detail import art,relief,difference,measure
        import numpy as np
        for name,passes in [('halo',False),('roll',False),('fold',True)]:
            d=ROOT/'runs'/f'ember-{name}-turn'
            raw=d/'four/raw_maps.npz'
            done=d/'contour/four/shell/projection.npz'
            for sample in [art(d/'sheet.png'),relief(raw),relief(done)]:
                self.assertTrue(sample['available'])
                self.assertEqual(sample['passed'],passes)
            side=difference(raw,done)['side']
            self.assertGreater(side['coverage'],.8)
            if passes:
                self.assertGreater(side['within_one'],.55)
                self.assertLess(side['median_mm'],.7)
                self.assertGreater(relief(done)['central_projection_mm'],4.)
        a=np.zeros((128,128))
        self.assertFalse(measure(a,2,64,100)['passed'])
        a[60,70]=np.nan
        self.assertFalse(measure(a,2,64,100)['available'])

    def test_author_entry(self):
        with tempfile.TemporaryDirectory(dir=TEMP/'tmp') as stage:
            root=Path(stage)
            with patch.object(pr,'ROOT',root),patch.object(f,'ROOT',root):
                d=pr.draft('turn-test','眠梭','想把梦多抱一会儿。')
                self.assertTrue(tj.enabled(d))
                self.assertEqual(w.phase(d),'draft')
                self.assertEqual(read(d/'intent/45/request.json')['images'],[intent.FEED.name])
                with self.assertRaises(ValueError):w.store_picture(d,'sheet',pic('dew-b'))
                w.store_picture(d,'oblique',intent.FEED)
                self.assertFalse(intent.review_job(d)['passed'])
                w.store_picture(d,'oblique',hero('dew'))
                self.assertTrue(intent.review_job(d)['passed'])
                self.assertEqual(digest(tj.handoff(d)[1]),digest(ROOT/'drawing/16/art/dew.png'))
                w.store_picture(d,'sheet',pic('dew-j'))
                self.assertEqual(w.phase(d),'unchecked')
                with patch.object(f.frozen,'infer',side_effect=AssertionError('bad artwork reached inference')):
                    with self.assertRaisesRegex(ValueError,'二维拦截'):f.execute(d.name)
                self.assertEqual(w.phase(d),'revise')
                self.assertFalse(read(d/'precheck/dispatch.json')['passed'])
                self.assertFalse((root/'runs/turn-test-turn').exists())
                guide=d/tj.current(d)['guide']
                self.assertTrue(guide.is_file())
                rev=w.revise_job(d)
                self.assertEqual(w.phase(rev),'draft')
                self.assertEqual(read(rev/'revision.json')['trail'][0]['stage'],'drawing')
                self.assertEqual(digest(tj.approved_intent(d)),digest(tj.approved_intent(rev)))
                self.assertFalse((rev/'sheet.png').exists())
                w.store_picture(rev,'sheet',pic('dew-j'))
                self.assertFalse(f.check(rev.name)['passed'])
                self.assertIn('已退回',read(rev/'precheck/preflight.json')['errors'][0])
                w.store_picture(rev,'sheet',pic('dew-b'))
                self.assertTrue(f.check(rev.name)['passed'])
                self.assertEqual(w.phase(rev),'ready')
                w.store_picture(d,'sheet',guide)
                self.assertFalse(f.check(d.name)['passed'])
                self.assertIn('参考底图',read(d/'precheck/preflight.json')['errors'][0])
                w.store_picture(d,'sheet',pic('dew-b'))
                self.assertEqual(pr.preflight(d),digest(pic('dew-b')))
                w.stamp_check(d,digest(pic('dew-b')),True)
                self.assertEqual(w.phase(d),'ready')
                self.assertTrue(tj.current(d,True)['passed'])
                m=read(d/'precheck/dispatch.json')
                export=d/'precheck'/m['directory']
                self.assertEqual(digest(export/'02-right.png'),digest(d/'turn/measure/views/left.png'))
                self.assertEqual(digest(export/'04-left.png'),digest(d/'turn/measure/views/right.png'))
                (root/'runs').mkdir(exist_ok=True)
                job=f.prepare(d.name,False)
                self.assertEqual(read(job/'inputs.json'),read(ROOT/'runs/turn-dew-b/inputs.json'))
                with patch.object(f.frozen,'infer',side_effect=AssertionError('unexpected inference')):
                    with self.assertRaisesRegex(ValueError,'没有原模'):f.origin(job,'four',False)
                with self.assertRaises(ValueError):f.attach_glb(job,pic('dew-b'))
                f.attach_glb(job,ROOT/'runs/turn-dew-b/four/raw.glb')
                self.assertEqual(f.origin(job,'four',False),'import')
                rec=f.model_review(job)
                self.assertTrue(rec['passed'])
                self.assertIsNone(rec['holdout']['true_held_out'])
                with self.assertRaisesRegex(ValueError,'来源变动'):
                    f.attach_glb(job,ROOT/'runs/turn-sprig-b/four/raw.glb')
                a=export/'02-right.png'
                val=a.read_bytes();atomic(a,b'bad')
                self.assertEqual(w.phase(d),'unchecked')
                atomic(a,val)
                self.assertEqual(w.phase(d),'ready')
                r=read(d/'role.json');dump(d/'role.json',dict(r,story='改稿'))
                self.assertEqual(w.phase(d),'unchecked')
                dump(d/'role.json',r)
                self.assertEqual(w.phase(d),'ready')
                w.store_picture(d,'oblique',hero('ember'))
                self.assertEqual(w.phase(d),'unchecked')
                self.assertFalse(read(d/'precheck/dispatch.json')['passed'])
                with self.assertRaises(ValueError):tj.handoff(d)
                intent.review_job(d)
                self.assertFalse(f.check(d.name)['passed'])
                self.assertEqual(w.phase(d),'revise')
                self.assertEqual(read(d/'turn/gate.json')['route'],'redraw')
    def test_model_rejection_loop(self):
        with tempfile.TemporaryDirectory(dir=TEMP/'tmp') as stage:
            root=Path(stage)
            with patch.object(pr,'ROOT',root),patch.object(f,'ROOT',root),patch.object(f.frozen,'infer',side_effect=AssertionError('No inference on review')):
                d=pr.draft('reject-k','搭便车','蜗牛在我头上睡着了。')
                with self.assertRaisesRegex(ValueError,'45°'):f.check(d.name)
                role=read(d/'role.json')
                dump(d/'role.json',dict(role,accents=read(ti.BASE/'marks.json')['dew']))
                w.store_picture(d,'oblique',hero('dew'))
                self.assertTrue(intent.review_job(d)['passed'])
                w.store_picture(d,'sheet',pic('dew-k'))
                bad=f.execute(d.name,external=ROOT/'runs/turn-dew-k/four/raw.glb')
                self.assertEqual(bad['route'],'redraw')
                self.assertEqual(w.phase(d),'model_revise')
                self.assertFalse((root/'runs/reject-k-turn/four/shell').exists())
                self.assertFalse((d/'result.json').exists())
                rev=w.revise_job(d)
                self.assertEqual(read(rev/'role.json'),read(d/'role.json'))
                self.assertIn('右前', (rev/'views-brief.txt').read_text(encoding='utf8'))
                self.assertEqual(read(rev/'revision.json')['trail'][0]['stage'],'model')
                w.store_picture(rev,'sheet',pic('dew-k'))
                self.assertFalse(f.check(rev.name)['passed'])
                w.store_picture(rev,'sheet',pic('dew-b'))
                self.assertTrue(f.check(rev.name)['passed'])
                self.assertEqual(w.phase(rev),'ready')
                self.assertFalse((rev/'started.json').exists())
                atomic(d/'precheck/revision-brief.txt','changed')
                with self.assertRaisesRegex(ValueError,'变动'):w.revise_job(d)
    def test_volume_and_seat_specific_redraw(self):
        from studio import turn_reserve
        with tempfile.TemporaryDirectory(dir=TEMP/'tmp') as stage:
            root=Path(stage)
            a=ti.BASE/'volume'
            with patch.object(pr,'ROOT',root),patch.object(f,'ROOT',root),patch.object(f.frozen,'infer',side_effect=AssertionError('no inference')):
                d=pr.draft('round-test','烤霞','把第一只可颂留到最后。',rounded=True)
                w.store_picture(d,'oblique',a/'calf-b/raw.png')
                self.assertTrue(intent.review_job(d)['passed'])
                w.store_picture(d,'sheet',a/'plate-b/raw.png')
                b=f.check(d.name)
                self.assertFalse(b['passed'])
                self.assertFalse(b['volume']['passed'])
                self.assertFalse(read(d/'precheck/dispatch.json')['passed'])
                self.assertGreater(b['secondary']['match']['front_back'],.95)
                self.assertLess(b['volume']['range_pct'][1],-12)
                self.assertTrue(tj.redraw_input(d)[0].is_file())
                w.store_picture(d,'sheet',a/'plate-e/raw.png')
                e=f.check(d.name)
                self.assertTrue(e['volume']['passed'])
                self.assertFalse(e['reserve']['passed'])
                self.assertEqual(e['reserve']['settings'],turn_reserve.basis())
                self.assertEqual(len(e['reserve']['rings']),24)
                self.assertLess(e['reserve']['minimum_mm'],-6)
                self.assertFalse(read(d/'precheck/dispatch.json')['passed'])
                guide,brief=tj.redraw_input(d)
                self.assertEqual(digest(guide),digest(ti.BASE/'reserve/basis/underlay.png'))
                self.assertIn('只附一张',brief)
                rev=w.revise_job(d)
                self.assertEqual(tj.redraw_input(rev)[1],brief)
                self.assertEqual(digest(tj.redraw_input(rev)[0]),digest(guide))
                w.store_picture(rev,'sheet',guide)
                self.assertFalse(f.check(rev.name)['passed'])
                w.store_picture(rev,'sheet',ti.BASE/'reserve/seat-a/sheet.png')
                self.assertFalse(f.check(rev.name)['passed'])
                w.store_picture(rev,'sheet',ti.BASE/'reserve/seat-b/sheet.png')
                last=f.check(rev.name)
                self.assertTrue(last['passed'])
                self.assertGreater(last['reserve']['minimum_mm'],1.)
                self.assertTrue(tj.current(rev,True))
                self.assertFalse((root/'runs').exists())
                atomic(rev/'revision/underlay.png',b'changed')
                self.assertFalse(tj.current(rev,True))
    def test_slice_retry(self):
        from studio.turn_shop import retry_native_plate
        from studio import slicer
        logs=[]
        answer={'sha256':'project','sliced_sha256':'test'}
        original=slicer.native_plate
        with patch.object(slicer,'native_plate',side_effect=[RuntimeError('3221225477'),answer]) as call:
            with retry_native_plate(logs):
                self.assertEqual(slicer.native_plate('d',['a.stl'],'test.3mf',{}),answer)
            self.assertEqual(call.call_args_list[0],call.call_args_list[1])
        self.assertEqual([r['ok'] for r in logs],[False,True])
        with patch.object(slicer,'native_plate',side_effect=RuntimeError('wrong settings')) as call:
            with retry_native_plate(logs):
                with self.assertRaisesRegex(RuntimeError,'wrong settings'):
                    slicer.native_plate('d',['a.stl'],'test.3mf',{})
            self.assertEqual(call.call_count,1)
        self.assertIs(original,slicer.native_plate)
    def test_missing_feature_and_order(self):
        key='dew-i'
        d=ti.BASE/'cases'/key/'audit';r=read(d/'gate.json')
        rule=read(ti.BASE/'marks.json')['dew']
        self.assertTrue(ti.check_identity(d/'intent-proof.png',d/r['output'],rule)['passed'])
        rule[0]['observe']['right']=rule[0]['observe']['left']
        self.assertFalse(ti.check_identity(d/'intent-proof.png',d/r['output'],rule)['passed'])
    def test_without_hand_labelled_regions(self):
        from studio.turn_marks import locate
        for example in ('dew-b','dew-d','dew-i','dew-k','dew-m','dew-n','ember-g','sprig-b'):
            folder=ti.BASE/'cases'/example/'audit'
            report=read(folder/'gate.json')
            views=ti.boxes(folder/report['output'])
            photo=ti.np.asarray(ti.Image.open(folder/'intent-proof.png').convert('RGB'))
            observed=locate(photo,views)
            self.assertTrue(observed['points'])
            self.assertEqual(observed['errors'],[])
            if example.startswith('dew-'):
                self.assertTrue(locate(photo,dict(views,back=views['front']))['errors'])
                self.assertTrue(locate(photo,dict(views,front=views['back'],back=views['front'],
                                    right=views['left'],left=views['right']))['errors'])
    def test_bad_files_and_local_origin(self):
        with tempfile.TemporaryDirectory(dir=TEMP/'tmp') as stage:
            st=Path(stage)
            p=st/'invalid.png';atomic(p,b'not an image')
            self.assertFalse(ti.gate(p,hero('ember'),st)['passed'])
            job=ROOT/'runs/turn-sprig-b'
            self.assertEqual(f.origin(job,'four',False),'local')
            fake=st/'four';fake.mkdir(exist_ok=True)
            for name in ['inputs.json','four.npz','four/raw.glb']:
                atomic(st/name,(job/name).read_bytes())
            meta=read(job/'four/raw.inference.json')
            dump(fake/'raw.inference.json',dict(meta,view_names=['front','right','back','left']))
            with self.assertRaisesRegex(ValueError,'不一致'):f.origin(st,'four',False)

if __name__=='__main__':unittest.main(verbosity=2)
