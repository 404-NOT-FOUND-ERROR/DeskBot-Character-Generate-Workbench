"""Measure real S17 latch and locator clearances in the admitted 2D drawing.

The XZ rings are necessary bounds for a split along Y. An adequate projection
is NOT proof of local depth, mechanical strength, or fidelity on a 3D surface.
No rendered carrier, second shell, or visible holes are added to the feed.
"""
import numpy as np
from studio.common import digest,signature
from studio.turnaround import boxes,N,MM,SPEC,spans
from studio.mechanics import fasteners,cfg

VERSION='seat-projection/1'
THRESHOLDS=(205,220,235)
ALLOWANCE=0.5
STEPS=180

def rings():
    params=cfg()
    m=params['latch']
    wall=params['minimum_skin_mm']
    for group in ['head','body']:
        latches,pins=fasteners(group)
        for i,(x,z) in enumerate(latches,1):
            yield (group,'latch',i,x,z,m['bore']*.5+m['lead']+.01+wall)
        for i,(x,z,d) in enumerate(pins,1):
            yield (group,'pin',i,x,z,(d+params.get('pin_play',.36))*.5+.20+wall)

def basis():
    return signature([VERSION,list(rings()),THRESHOLDS,ALLOWANCE,STEPS])

def check(path):
    art=boxes(path);t=np.linspace(0,2*np.pi,STEPS,endpoint=False)
    result=[]
    for name,sign in [('front',-1),('back',1)]:
        level=art[name].min(axis=2)
        pos={'front':'正面','back':'背面'}[name]
        if level.shape!=(N,N):raise ValueError('固定件投影必须使用校准四视图。')
        bounds=[]
        for cut in THRESHOLDS:
            mask=level<cut
            a,b=spans(mask)
            bounds.append((np.where(mask.any(1),a,N),np.where(mask.any(1),b,0)))
        for group,kind,num,x,z,r in rings():
            iy=np.floor(SPEC['desk']-(z+r*np.sin(t))*MM).astype(int)
            ix=N*.5+sign*(x+r*np.cos(t))*MM
            margins=[float(np.min(np.minimum(ix-a[iy],b[iy]-ix))/MM) for a,b in bounds]
            label=pos+('左' if sign*x<0 else '右')+('头侧' if group=='head' else '衣身')
            result.append(dict(view=name,group=group,label=label,kind=kind,index=num,x_mm=x,z_mm=z,
                required_radius_mm=round(r,3),margin_mm=round(margins[1],3),checks_mm=np.round(margins,3).tolist(),
                passed=max(margins)>=-ALLOWANCE))
    deficits={}
    for group in ('head','body'):
        deficits[group]=max(0.,-min(max(q['checks_mm']) for q in result if q['group']==group))
    warnings=[]
    failing=[q for q in result if not q['passed']]
    for group in ('head','body'):
        problems=[q for q in failing if q['group']==group]
        if not problems:continue
        worst=min(problems,key=lambda q:q['margin_mm'])
        warnings.append(f"{worst['label']}的轮廓在离桌面 {worst['z_mm']:.1f} mm 处，比固定件和保留壁厚少 {-worst['margin_mm']:.1f} mm。"
            +('请让正背两面的头侧、腮部向外展开，在耳根内侧留下实心厚度。' if group=='head'
             else '请加宽衣身两侧，让手臂或衣褶厚实地接回躯干。'))
    return dict(method=VERSION,source=digest(path),settings=basis(),thresholds=THRESHOLDS,
        ring_samples=STEPS,tolerance_mm=ALLOWANCE,rings=result,deficits_mm=deficits,
        minimum_mm=min(q['margin_mm'] for q in result),failed=len(failing),passed=not failing,errors=warnings,
        guide=dict(head_mm=round(float(min(10.,deficits['head']+2.25)),2) if deficits['head']>ALLOWANCE else 0.,
                   body_mm=round(float(min(7.,deficits['body']+1.55)),2) if deficits['body']>ALLOWANCE else 0.),
        interpretation='正背投影共检查 24 处外缘。负值表示可能需要在制壳时填入材料，正值不代表深度或强度已通过。')
