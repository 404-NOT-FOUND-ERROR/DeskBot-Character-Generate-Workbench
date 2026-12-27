"""Optional closure stock above the last S17 fastener, with a measured regression guard.

The front seam, aperture, assembly direction, internal mold and test suite are fixed.
Only the extra exterior fairing above the top row may retract. No colour channels,
role IDs, new ornaments or labels are used to alter the mesh.
"""
import numpy as np
from contextlib import contextmanager
from pathlib import Path
from studio.common import read,dump,digest,signature
from studio import turn_fit as fit
from interface import fasteners,ease,smin
from alignment import X0,Z0,PPM,SIZE
from studio.turn_shop import inspect_result
from studio.turn_detail import difference

V=fit.v3
original=V.use_offset
SPEC=dict(method='crown-return/1',margin_above_fastener=6.,ramp_mm=15.,
          retreat=4.6,seat_factor=.55,blend_factor=1.35)
TOP=max(r[1] for rows in fasteners('head') for r in rows)+SPEC['margin_above_fastener']
BAND=(12.,25.,100.,116.)
LIMIT=dict(min_area_mm2=48.,min_before_loss=.25,min_gain=.12,
           max_main_drop=.003,max_side_drop=.01,minimum_kept=.97)
def ramp(z):
    return ease((z-TOP)/SPEC['ramp_mm'])

def upper_stock(g,x,y,z):
    if g!='head' or z.max()<=TOP:return fit.close_carrier(g,x,y,z)
    level,info=fit.mold_sdf(g)
    wall=V.base_query(level,info,x,y,z)-2.08
    bridge=fit.previous(g,x,y,z)+ease((np.abs(y)-4.8)/11.)*5.70*ease((z-46.)/10.)
    return smin(wall,bridge+SPEC['retreat']*ramp(z),1.35)

def query(field,meta,x,y,z):
    if z.max()<=TOP:return original(field,meta,x,y,z)
    cfg=V.cfg()
    seat=cfg['joint_gap_mm']*.5+cfg['minimum_skin_mm']+cfg['nozzle_mm']
    # Keep the central tuft, narrow hooks and the fastening planes on the original seam rule.
    flank=ease((np.abs(x-V.XC)/V.D_GLASS-.14)/.11)
    weight=flank*ramp(z)
    start=seat*(1.+(SPEC['seat_factor']-1.)*weight)
    extent=seat*(3.+(SPEC['blend_factor']-3.)*weight)
    yy=y*ease((np.abs(y)-start)/extent)
    actual=V.displacement(x,yy,z,meta['screen_drive'])
    return V.base_query(field,meta,*actual)

@contextmanager
def fitted():
    if fit.make_shell.carrier is not fit.previous or V.use_offset is not original:
        raise RuntimeError('请在单独的制壳进程运行。')
    fit.make_shell.carrier=upper_stock
    V.use_offset=query
    try:yield
    finally:
        V.use_offset=original
        fit.make_shell.carrier=fit.previous

def adapt(job):
    if not read(job/'four/projection-audit.json')['passed']:raise ValueError('必须先通过三维原模复核。')
    child=job/'crown'
    fit.link_inputs(job,child)
    meta=dict(algorithm=SPEC['method'],configuration=SPEC,inputs=digest(job/'input-proof.json'),
        geometry=digest(job/'four/raw.glb'),reference=digest(Path(__file__)),stock=digest(fit.__file__),
        mold=signature([digest(fit.ASSETS/(g+'_fit.npz')) for g in ['body','head']]))
    record=child/'recipe.json'
    if record.exists() and read(record)!=meta:raise ValueError('头顶工艺版本已变，保留原结果并另开任务。')
    dump(record,meta)
    with fitted():fit.engineering(child)
    return child

def field_check(before,after):
    """The denominator includes every ray in the raw origin, even if the result has no hit."""
    with np.load(before) as a,np.load(after) as b:
        x=(X0-np.arange(SIZE)[None,:]-.5)/PPM
        z=(Z0-np.arange(SIZE)[:,None]-.5)/PPM
        u,v=a['front_d'],b['front_d']
        def probe(lo,hi,low,high):
            hits=np.isfinite(u)&(x>lo)&(x<hi)&(z>=low)&(z<high)
            n=int(hits.sum())
            dist=np.abs(v-u)[hits&np.isfinite(v)]
            return dict(rays=n,kept=len(dist),coverage=round(len(dist)/max(1,n),6),
                area_mm2=n/PPM**2,within_one=round(float(np.sum(dist<=1.))/max(n,1),6),
                median_mm=round(float(np.median(dist)),4) if len(dist) else None)
        lo,hi,z1,z2=BAND
        left=probe(-hi,-lo,z1,z2);right=probe(lo,hi,z1,z2)
        both=(abs(x)>lo)&(abs(x)<hi)&(z>=z1)&(z<z2)&np.isfinite(u)
        dist=np.abs(v-u)[both&np.isfinite(v)]
        return dict(a=left,b=right,combined=dict(rays=int(both.sum()),kept=len(dist),
            within_one=round(float(np.sum(dist<=1.))/max(1,int(both.sum())),6),
            median_mm=round(float(np.median(dist)),4) if len(dist) else None),
            upper=probe(-39.,39.,94.,116.),middle=probe(-12.,12.,100.,116.),
            region=BAND,raw_sha256=digest(before),final_sha256=digest(after))

def inspect(job):
    s=job/'four/shell'
    a=job/'four/raw_maps.npz';b=s/'projection.npz'
    for p in (a,b):
        v=read(p.parent/'projection-audit.json')
        if not v['passed'] or digest(p)!=v['from_maps']:raise ValueError('局部投影记录失效。')
    measured=field_check(a,b)
    measured['side']=difference(a,b)['side']
    return measured

def useful(b):
    return all(b[k]['area_mm2']>=LIMIT['min_area_mm2'] and
               1.-b[k]['within_one']>=LIMIT['min_before_loss'] for k in ('a','b'))

def compare(before,after,base,new):
    """Supplementary rule for a local rerun only. No exception to a hard gate."""
    if not before['passed'] or not after['passed'] or base['raw_sha256']!=new['raw_sha256']:
        raise ValueError('只能比较同一来源、已通过工程复核的壳。')
    tests=dict(minimum=useful(base),
        stable=all(after['metrics'][k]>=before['metrics'][k]-LIMIT['max_main_drop'] for k in before['metrics']),
        near=all(new[k]['coverage']>=LIMIT['minimum_kept'] for k in ('a','b')),
        both=all(new[k]['within_one']-base[k]['within_one']>=LIMIT['min_gain'] for k in ('a','b')),
        center=new['middle']['within_one']>=base['middle']['within_one']-LIMIT['max_side_drop'],
        side=new['side']['within_one']>=base['side']['within_one']-LIMIT['max_side_drop'],
        upper=new['upper']['within_one']>base['upper']['within_one'])
    return dict(accepted=all(tests.values()),tests=tests,limits=LIMIT,before=base,after=new)

def compatible(before,after):
    a=inspect_result(before,'four');b=inspect_result(after,'four')
    if not (a['identity']==b['identity'] and a['inputs']==b['inputs']
        and all(b['sha256'][k]==v for k,v in a['sha256'].items() if not k.startswith('head_'))):
        raise ValueError('同稿头部工艺对比中，衣身、销或磁铁位发生了变化。')
