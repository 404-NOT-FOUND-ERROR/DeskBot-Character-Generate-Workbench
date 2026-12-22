"""Separate fit samples at the two plate orientations used in this build. No edits to the full set."""
from studio.printing import *
from studio.common import _printer
import json,zipfile
def create(folder):
    folder=Path(folder)
    basis=cfg()
    basis['infill_pct']=8
    ctx=_printer.set(basis)
    try:
        cutters=[]
        T=5.
        blank=slot_y([0,T/2,0],37,31,T,1.7)
        columns=[]
        for j,delta in enumerate([-.1,0,.1]):
            x=-11+11*j
            sizes=[]
            for k,(kind,d,depth) in enumerate([('latch',4.25,2.16),('identity',3.25,1.16),('pin26',2.96,2.52),('pin30',3.36,2.52)]):
                z=8.4-6.35*k
                r=(d+delta)*.5
                cutters.append(yrod(x,T,z,r,2*depth))
                if kind=='latch':
                    cutters.append(rod([x,T+.01-.085,z],[0,-1,0],r+.16,.17,r))
                if kind.startswith('pin'):
                    cutters.append(rod([x,T-.09,z],[0,-1,0],r+.2,.24,r))
                sizes.append(dict(key=kind,diameter=round(r*2,2),depth=depth))
            for tick in range(j+1):cutters.append(yrod(x-j*1.25+tick*2.5,T,13.05,.61,1.4))
            columns.append(dict(dots=j+1,source='main' if j==1 else 'alternate',bores=sizes))
        part=cut(blank,cutters)
        parts={'coupon_flat':part.rotate([90,0,0]),'coupon_upright':part,**sample_inserts()}
        files,models=write_stl(folder,parts)
        r=manufacture(folder,files)
        assert r['slice_ok'] and len(r['projects'])==1
        assert len(r['projects'][0]['plates'])==1
        assert len(r['projects'][0]['plates'][0]['objects'])==len(files)
        info={'purpose':'单独的小样。只对照孔的实际打印尺寸与方向。','standalone':True,'calibrated':False,'columns':columns,
              'layout':'从有点数的一边向下依次为闭合磁铁、识别磁铁、细销、粗销。两点列对应原图纸。只测配合，不涂胶。','slice':r}
        dump(folder/'instructions.json',info)
        print(r['total_grams'],r['total_seconds'])
    finally:_printer.reset(ctx)
if __name__=='__main__':create(ROOT/'build/gauge')
