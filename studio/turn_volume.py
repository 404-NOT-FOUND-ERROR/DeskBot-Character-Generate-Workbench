"""Test a family of round cross-sections in the original S17 camera.
Only 2D silhouette intervals are measured. No generated mesh, hidden fit or rescaling.
"""
import numpy as np
from studio.common import read,digest
from studio.turnaround import MM, N, SPEC, boxes, spans, intent_window
from studio.reprojection import intended_shape
from measure import foreground

METHOD='round-span-1'
LIMIT=12.
SHAPES=(2.,2.5,3.,4.)

def mode(role):
    profile=role.get('body_profile','observe')
    if profile not in ('observe','rounded'):raise ValueError('请使用 observe 或 rounded 衣身类型。')
    return profile

def compare(plate,hero,profile='observe'):
    """Compare two opposite pairs at 22 physical heights with one fixed perspective.
    The 2.0 to 4.0 Lp family spans a ball to a soft rectangular cross-section.
    A stance with side props or open limbs is not forced to use this assumption.
    """
    if profile not in ('observe','rounded'):raise ValueError('未知的体量检测选项。')
    cam=read(intent_window.GEOM)
    P=np.array(cam['camera']['P']);size=cam['size']
    z=np.arange(8.,30.);idx=np.rint(SPEC['desk']-z*MM).astype(int)
    imgs=boxes(plate)
    axes={}
    for name,image in imgs.items():
        mask,_=foreground(image)
        lo,hi=spans(mask[idx,::-1] if name in ('front','right') else mask[idx])
        if np.any(hi<=lo):raise ValueError('衣身轮廓不连续，无法核对斜侧宽度。')
        axes[name]=np.array([(.5*(lo+hi)-N*.5)/MM,.5*(hi-lo)/MM])
    x,rx=.5*(axes['front']+axes['back'])
    y,ry=.5*(axes['left']+axes['right'])
    u,v,w=P@np.array([x,y,z,np.ones_like(x)])
    rows=np.rint(v/w).astype(int)
    masks=intended_shape(hero,size)
    actual=np.asarray([np.diff(spans(m[rows]),axis=0)[0] for m in masks])
    if (actual<1).any():
        return dict(available=False,method=METHOD,passed=profile=='observe',profile=profile,
            tip='意向图在衣身区缺失，重新核对站姿和桌面。')
    t=np.linspace(0,2*np.pi,256,endpoint=False)
    cosine=np.cos(t);sine=np.sin(t)
    metrics=[]
    for q in SHAPES:
        a=rx[:,None]*np.sign(cosine)*abs(cosine)**(2/q)
        b=ry[:,None]*np.sign(sine)*abs(sine)**(2/q)
        pixels=(u[:,None]+P[0,0]*a+P[0,1]*b)/(w[:,None]+P[2,0]*a+P[2,1]*b)
        expected=np.ptp(pixels,axis=1)
        delta=100.*(expected/actual-1.)
        metrics.append(dict(power=q,width_pct=round(float(np.median(delta[1])),2),
                  three_thresholds=np.round(np.median(delta,axis=1),2).tolist(),
                  p75_abs_pct=round(float(np.percentile(abs(delta[1]),75)),2)))
    # Only return to drawing if all three masks and all four plausible profiles
    # agree on the sign of a large discrepancy, and the role declares a round body.
    errors=np.array([item['three_thresholds'] for item in metrics])
    sign='窄' if np.max(errors)<-LIMIT else '宽' if np.min(errors)>LIMIT else ''
    lo,hi=round(float(np.min(errors)),2),round(float(np.max(errors)),2)
    warning='' if not sign else (f'按圆润坐姿核对，衣身比 45° 意向偏{sign}，宽度估计偏差 {lo:+.1f}% 至 {hi:+.1f}%。'
          '请同时调整正背宽度和两侧纵深，保留头身分界和接地高度。')
    ratio=1./(1.+metrics[1]['width_pct']/100.)
    return dict(available=True,method=METHOD,profile=profile,band_mm=[8,29],source=digest(plate),
        intent=digest(hero),camera=digest(intent_window.GEOM),samples=len(z),tolerance_pct=LIMIT,
        checks=metrics,range_pct=[lo,hi],tip=warning,warning_only=profile=='observe',
        passed=not sign or profile=='observe',suggested_guide_factor=round(float(np.clip(ratio,.8,1.28)),4))
