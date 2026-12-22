"""Offline smoke tests of the user-facing desktop bridge and production preflight."""
from pathlib import Path
import shutil,sys,tempfile,subprocess
from unittest.mock import patch
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]))
import produce,workshop,paper07
from studio.common import ROOT,digest,read

def check():
    from revision07 import observe,explain
    for tag in ['v3','v11','v15','v17','v18']:
        d=here/tag
        ev=observe(d/'test-fit')
        feedback=read(d/'feedback.json')
        assert feedback['sheet']==digest(d/'sheet.png')
        # Historical GLBs live in the optional replay archive. Match both independent
        # inference records and the fit even in the portable, evidence-only checkout.
        for folder in ('check','test-fit'):
            path=d/folder/'four'
            assert feedback['model']==read(path/'raw.inference.json')['glb_sha256']==read(path/'fit.json')['source_sha256']
            raw=path/'raw.glb'
            if raw.is_file():assert feedback['model']==digest(raw)
        if tag=='v17':
            assert feedback['model']==digest(ROOT/'jobs/rain-09/review/hunyuan-original.glb')
        assert feedback['observations']==ev and feedback['suggestions']==explain(ev)
        if tag=='v3':assert ev['wall']<ev['nominal'] and '壁厚' in ''.join(explain(ev))
        if tag in ('v15','v18'):assert ev['disconnect']=='head_front' and '前片' in ''.join(explain(ev))
        if tag=='v11':assert not explain(ev) and ev['optics_passed']
        if tag=='v17':assert ev['geometry_passed'] and '6.3 毫米' in ''.join(explain(ev))
    print('Geometric feedback verified',flush=True)
    with tempfile.TemporaryDirectory(prefix='test-07-',dir=ROOT/'.cache/tmp') as folder:
        tmp=Path(folder)
        with patch.object(workshop,'TEMP',tmp):
            assert workshop.CASE_PAGE==ROOT/'jobs/rain-09/index.html'
            assert workshop.paper_page({})==ROOT/'jobs/rain-09/workbench.html'
            html=workshop.paper_page(dict(title='荷花',wish='</script><h5>untrusted',story='123-abc',voice='private-voice-126',expression='face-319')).read_text(encoding='utf8')
            assert '/*PREFILL*/null' not in html
            assert '123-abc' in html and 'untrusted' in html and '</script><h5>' not in html
            assert 'private-voice-126' not in html and 'face-319' not in html
        with patch.object(produce,'address',return_value=(tmp/'check',tmp/'base',tmp/'final')):
            job=produce.draft('demo-test','听雨','测试')
            assert digest(job/'S17.png')==digest(here/'plates/original.png')
            assert digest(job/'S17-mask.png')==digest(here/'plates/mask.png')
            assert digest(job/'S17-keep.png')==digest(here/'plates/preview.png')
            out=job/'precheck'
            def rejected(match):
                try:produce.preflight(job)
                except (ValueError,subprocess.SubprocessError):pass
                else:raise AssertionError('Bad paper accepted')
                pre=read(out/'preflight.json')
                assert not pre['passed'] and match in str(pre['errors']),pre['errors']
                assert (out/'index.html').exists() and (out/'revision-brief.txt').exists()
                assert not (tmp/'base').exists()
            for v,match in [('v4','白缝'),('v5','过宽'),('v9','屏幕')]:
                shutil.copyfile(here/v/'sheet.png',job/'sheet.png')
                rejected(match)
                print('Rejected',v,flush=True)
            shutil.copyfile(here/'v11/sheet.png',job/'sheet.png')
            with patch.object(paper07,'analyze',side_effect=subprocess.TimeoutExpired(['node'],70)):
                rejected('未完成')
            import measure
            previous=measure.rear_clue
            shutil.copyfile(here/'v17/sheet.png',job/'sheet.png')
            assert produce.preflight(job)==digest(here/'v17/sheet.png')
            info=read(out/'preflight.json')
            assert info['passed'] and info['rear_processing']['detected_pattern']['dots']==6
            assert measure.rear_clue is previous
            try:
                with paper07.ports_in_geometry():raise RuntimeError('simulated interruption')
            except RuntimeError:pass
            assert measure.rear_clue is previous
            shutil.copyfile(here/'v11/sheet.png',job/'sheet.png')
            assert produce.preflight(job)==digest(here/'v11/sheet.png')
            info=read(out/'preflight.json')
            assert info['passed'] and not info['paper']['issues']
            assert all(e['fullGap'] for e in info['paper']['views'].values())
            assert not (tmp/'base').exists()
            print('Desktop, fail-closed preflight and four original images passed')
if __name__=='__main__':check()
