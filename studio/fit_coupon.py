"""Two spare pairs of real bores, one in each manufacturing orientation."""
from pathlib import Path
from studio.common import ROOT, digest, read, dump
from studio import turn_release, turn_shop
from studio.common import _printer
from studio.mechanics import cut_tools, fasteners, block, cut, pin, yrod
from studio.printing import write_stl
from studio.slicer import manufacture
import numpy as np

DEST=ROOT/'release/S17-18/fit-pairs'
DATA={
 'head':[(-8.,'closure',4.25,2.16),(0.,'thin',2.96,2.52),(8.,'thick',3.36,2.52)],
 'body':[(-12.,'closure',4.25,2.16),(-4.,'thin',2.96,2.52),(4.,'thick',3.36,2.52),(12.,'id',3.25,1.16)]
}
def blocks(spec):
    gap=spec['joint_gap_mm']/2
    result={}
    for group,dims in DATA.items():
        cuts=cut_tools(group,[])
        posts,pins=fasteners(group)
        # Copy the exact counterbores and angled mouths used to cut the shell halves.
        tools=[]
        for i,(x,name,bore,depth) in enumerate(dims):
            if name=='id':
                tools.append(yrod(x,gap,0,spec['identity']['bore']/2,spec['identity']['depth']*2))
            else:
                x0,z0=(posts[0] if i==0 else pins[i-1][:2])
                start=(0 if i==0 else 3*(len(posts)+i-1))
                tools.extend(c.translate((x-x0,0,-z0)) for c in cuts[start:start+3])
        length=8*len(dims)
        blank=block([0,2.2+gap,0],[length,4.4,10])
        # A full-depth end notch marks the larger closure magnet, visible from both faces.
        sample=cut(blank,tools+[yrod(-length/2,2.2,0,1,14)]).translate((0,-gap,0))
        if group=='head':sample=sample.rotate((90,0,0))
        for label in ['a','b']:
            result[f'coupon_{group}_{label}']=sample
    for d in [2.6,3.0]:
        for label in ['a','b']:result[f'pin_{round(10*d)}_{label}']=pin(d)
    return result

def measure(actual):
    """Cast through the read-back STL at the bore axis, at the rim and on solid stock."""
    checks={}
    for name,m in actual.items():
        if not name.startswith('coupon'):continue
        group=name.split('_')[1]
        local=m.rotate((-90,0,0)) if group=='head' else m
        evidence=[]
        for x,key,bore,depth in DATA[group]:
            def ray(t):
                hits=local.ray_cast((x+t,-1,0),(x+t,5,0))
                if not hits:raise ValueError((name,key,'missing material'))
                return float(hits[0].position[1])
            floor=ray(0)
            lip=ray(bore/2+.02)
            stock=ray(bore/2+.25)
            if abs(floor-depth)>.002 or abs(ray(bore/2-.02)-depth)>.002 or abs(stock)>.002 or lip>.25:
                raise ValueError((name,key,floor,lip,stock))
            if key!='id' and lip<.06:raise ValueError('Entry relief missing')
            evidence.append(dict(feature=key,x_mm=x,diameter_mm=bore,measured_depth_mm=round(floor,3),
                                 mouth_step_mm=round(lip,3)))
        checks[name]=evidence
    if len(checks)!=4:raise ValueError('Both sample pairs required')
    return checks

def gauge(profile,folder=DEST):
    g=Path(folder)
    script=digest(Path(__file__))
    config=g/'calibration.json'
    token=_printer.set(profile)
    try:
        if not config.exists():
            files,stored=write_stl(g,blocks(profile))
            checks=measure(stored)
            history=[]
            with turn_shop.retry_native_plate(history):
                sl=manufacture(g,files)
            dump(config,dict(geometry=script,sample_count=len(files),orientations=dict(head='bores down',body='bores horizontal'),
                  checks=checks,turn_one_strip_over='around the long axis',slice=sl,retries=history,
                  calibrated=False,physical_test=False))
        q=read(config)
        sl,proof=turn_release.plate_check(g,profile)
        if q['geometry']!=script or len(q['checks'])!=4 or q['slice']!=sl or len(proof)!=1:
            raise ValueError('Check the trial coupon and settings.')
        return g,sl
    finally:_printer.reset(token)

if __name__=='__main__':
    p,sl=gauge(turn_shop.spec())
    print(p,sl['total_grams'],sl['total_seconds'])
