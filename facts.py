"""Small public tables produced directly from the verified measurements. No fabricated values."""
from web_data import *
def facts():
    traces=[];arms={}
    for index in range(1,7):
        d=ROOT/'runs'/f'dawn-{index:02d}'
        f=d/'four/shell';m=read(f/'manifest.json')
        ok=m['geometry_validated'] and m['projection_validated']
        assert ok==(index not in (1,3))
        assert bool(list((f/'plates').glob('*.3mf')))==ok
        v=read(f/'fidelity.json')
        traces.append(dict(tag=f'{index:02d}',input='A' if index<=3 else 'B',passed=ok,wall=m['min_wall_sample_mm'],
                 target=v['target_to_assembly'],keep=v['raw_to_assembly_avg'],errors=read(f/'report.json')['errors']))
        if index in (1,4):
            reports=read(d/'comparison.json')['reports']
            label='A' if index==1 else 'B'
            arms[label]=dict(folder=d.name,one=reports['one']['comparison'],four=reports['four']['comparison'],
                arm_seconds={a:read(d/a/'raw.inference.json')['seconds']for a in ('one','four')},
                pre=read(d/'preflight.json'),side=read(d/'side-observation.json')['estimate_y_mm'],
                fit=read(ROOT/'runs'/('dawn-03' if index==1 else 'dawn-05')/'four/optical-fit.json'))
    fill=[]
    for pct in [6,8,12]:
        t=F if pct==12 else F/'study'/('infill-'+str(pct))
        sl=read(t/'slice.json');weight=read(t/'load.json')
        fill.append(dict(pct=pct,mass=sl['total_grams'],seconds=sl['total_seconds'],head=weight['head']['g'],
                 com=weight['head']['eccentricity_mm'],izz=weight['head']['izz_g_mm2'],support=weight['support_g']))
    checks=read(F/'report.json'); sight=read(F/'sight.json')
    orig=read(F/'scene_check.json')
    assert len(orig['original_component_alignment'])==18 and orig['shell_object_match'] and orig['socket_count']==2
    assert digest(F/'assembly.blend')==orig['assembly_sha256']
    obj=dict(arms=arms,traces=traces,infill=fill,plates=read(ROOT/'audit/web-plates.json'),
             checks=dict(joins=checks['joins'],pockets=checks['front']['pockets'],motion=checks['motion'],
                          passages=sight['passages'],cone=sight['sight'],rays=sight['rays']['tested'],
                          ids=read(F/'manifest.json')['identity'],size=read(F/'manifest.json')['dimensions_mm']),
             replay=read(ROOT/'audit/repeatability.json'))
    js(W/'facts.js','S17_FACTS',obj)
    print(obj['infill'])
    return obj
if __name__=='__main__': facts()
