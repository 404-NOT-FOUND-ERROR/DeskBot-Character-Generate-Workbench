"""Portable offline tests for input errors, job identifiers and a paired collecting cycle."""
from studio.common import *
import tempfile
import run as baseline
from measure import measure
from wardrobe import demo
import pipeline_v4 as v4
def tests():
    if not __debug__:raise RuntimeError('Tests require assertions')
    assert v4.protocol()==read(v4.LOCK4)['protocol']
    r=ROOT/'runs/dawn-04'
    q=dict(protocol=baseline.verify(),cases={},inference_calls=0,physical=False)
    with tempfile.TemporaryDirectory(dir=TEMP/'tmp') as td:
        d=Path(td)
        ok=measure(r/'sheet.png',d/'good')
        assert ok['passed']
        for mode in ('one','four'):
            path=d/'good'/(mode+'.npz')
            meta=read(r/mode/'raw.inference.json')
            assert meta['image_input']==digest(path)
            assert digest(r/mode/'raw.glb')==meta['glb_sha256']
        with np.load(d/'good/one.npz') as f, np.load(d/'good/four.npz') as g:
            assert np.array_equal(f['front'],g['front'])
            assert len(g.files)==4 and len(f.files)==1
        q['source_and_raw_verified']=True
        import inspection
        import produce
        from view_order import guard
        protected=guard(d/'good',ok)
        assert protected['passed'] and all(v['decision']=='expected' for v in protected['side_order']['profiles'].values())
        role={'title':'<S17> & 测量','wish':'看清自己的模样。'}
        def page(folder,report):
            html=inspection.build(folder,role,report).read_text(encoding='utf8')
            assert '&lt;S17&gt; &amp; 测量' in html and '<S17>' not in html
            assert 'id="viz-final"' not in html
            return html
        normal=page(d/'good',ok)
        assert normal.count('aria-label="投影检查"')==4 and normal.count('class="mic"')==2
        assert normal.count('class="bound"')==4 and normal.count('class="neck"')==4
        assert normal.count('class="glass"')==6 and '等待三维验证' in normal
        # Rechecking with a broken sheet cannot reuse old derived arrays or a successful page.
        broken=d/'bad-sheet'
        broken.mkdir()
        dump(broken/'role.json',role)
        shutil.copytree(d/'good',broken/'precheck')
        atomic(broken/'sheet.png',b'not an image')
        try:produce.preflight(broken)
        except (ValueError,OSError):pass
        else:raise AssertionError('unreadable artwork accepted')
        rejected=(broken/'precheck/index.html').read_text(encoding='utf8')
        assert '需修订画稿' in rejected and '等待三维验证' not in rejected
        assert (broken/'precheck/revision-brief.txt').is_file()
        assert all(not (broken/'precheck'/p).exists() for p in ['one.npz','four.npz','inputs.json','masks.npz'])
        failure=read(broken/'precheck/preflight.json')
        assert failure['passed'] is False and failure['errors'] and not failure.get('views')
        assert '四视图文件无法解码' in rejected and not any((broken/'precheck/views').glob('*.png'))
        (broken/'sheet.png').unlink()
        try:produce.preflight(broken)
        except FileNotFoundError:pass
        else:raise AssertionError('missing artwork accepted')
        assert '未找到 sheet.png' in (broken/'precheck/index.html').read_text(encoding='utf8')
        q['projection_pages']={'calibration_views':4,'invalid_recheck':True,'missing_file':True,'role_escaped':True}
        cases={'duplicated_front':{'back':'front'},'inverted_front_back':{'front':'back','back':'front'},
            'side_order':{'left':'right','right':'left'},'duplicated_side':{'right':'left'}}
        for tag,order in cases.items():
            t=d/tag
            src=t/'views_in'
            src.mkdir(parents=True)
            for k in baseline.RULE['views']:
                shutil.copyfile(d/'good/views'/(order.get(k,k)+'.png'),src/(k+'.png'))
            rep=measure(src,t/'out')
            if tag=='side_order':
                report=guard(t/'out',rep)
                assert [v['decision'] for v in report['side_order']['profiles'].values()]==['opposite','opposite']
            q['cases'][tag]=dict(rejected=not rep['passed'],reasons=rep['errors'])
            assert not rep['passed'],tag
            rejected=page(t/'out',rep)
            assert '需修订画稿' in rejected and '等待三维验证' not in rejected
            assert not any((t/'out'/x).exists() for x in ('one.npz','four.npz','inputs.json'))
        from input_review import feedback
        q['side_order_checked']={'known_good':True,'opposite_caught':True}
        other=ROOT/'jobs/rain-01/round-A/sheet.png'
        if other.exists():
            reject=guard(d/'wrong',measure(other,d/'wrong'))
            assert len(reject['side_order']['errors'])==2 and not reject['passed']
            assert '124.0%' in feedback(reject) and '右上格疑似朝向反了' in feedback(reject)
            corrected=ROOT/'jobs/rain-01/sheet.png'
            okay=guard(d/'frog',measure(corrected,d/'frog'))
            assert okay['passed'] and all(v['decision']=='expected' for v in okay['side_order']['profiles'].values())
            q['side_order_checked']['second_character']=True
        from collection_plan import saved,choose,snapshot
        import make_shell
        import side_check
        approved=read(ROOT/'runs/dawn-06/four/shell/manifest.json')
        ctr=saved()
        key=digest(d/'good/views/front.png')
        selected=choose(key,ctr)
        assert selected['points']==approved['identity']['layout']['points']
        new=choose(signature(['another','test']),ctr)
        assert new['compared_sets']>=13 and new['points']!=selected['points']
        prev=make_shell.magnet_layout
        job=d/'fresh'
        job.mkdir()
        shutil.copytree(d/'good',job/'precheck')
        for repeat in range(2):
            with snapshot(job) as layout:
                assert layout==selected and make_shell.magnet_layout(key)==layout
                try:make_shell.magnet_layout('0'*64)
                except ValueError:pass
                else:raise AssertionError('input unexpectedly matched')
            assert make_shell.magnet_layout is prev
        q['placement']={'same_drawing':True,'different_design':True,'resume_checked':True,'new_pair_history':new['compared_sets']}
        side=side_check.estimate(d/'good')
        assert 6.6<side['estimate_y_mm']<6.8
        assert '底座为固定参照' in feedback(ok,dict(side,estimate_y_mm=11.3955))
        assert '未通过' in feedback(rep)
        assert '侧视' in feedback(ok,side)
        q['revision_prompts']=3
        for code in ['../../other','Sample not valid','x'*37,'foo/bar','one\\two']:
            from produce import address
            try:address(code)
            except ValueError:continue
            raise AssertionError(code)
        q['bad_job_names_rejected']=5
    q['reidentification']=demo()
    assert len(q['reidentification']['tests'])==14
    dump(ROOT/'audit/offline-tests.json',q)
    print('PASS',len(cases),'drawing rejections, 5 identifiers, 14 synthetic readings')
    return q
if __name__=='__main__':tests()
