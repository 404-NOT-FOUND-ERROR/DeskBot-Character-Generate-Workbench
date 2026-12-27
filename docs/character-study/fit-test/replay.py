"""Repeat just the shape and split stages on an existing local S17 field.
No model inference or manufacturing file is created. Cache paths are read-only.
"""
import sys,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
while not (ROOT/'make_shell.py').exists():
    if ROOT==ROOT.parent:raise RuntimeError("Run this file in the S17 project.")
    ROOT=ROOT.parent
sys.path.insert(0,str(ROOT))
import pipeline_v3 as v
from studio.common import read,dump,cfg,digest,signature,TEMP
from studio.solid import cut,tri,keep_main,save_np
from studio.mechanics import cut_tools,mold
from studio.checks import clearance
import numpy as np
import tempfile
scratch=TEMP/'fit-study'
def split(m):
    return sorted(m.decompose(),key=lambda s:-abs(s.volume()))
def stats(m):
    cc=split(m)
    def details(c):
        mesh=tri(c)
        return dict(volume_mm3=round(c.volume(),7),bounds_mm=mesh.bounds.round(6),center_mm=mesh.center_mass.round(6),triangles=c.num_tri())
    return dict(components=len(cc),large_mm3=round(cc[0].volume(),5),rest_mm3=round(sum(abs(c.volume()) for c in cc[1:]),7),others=[details(c) for c in cc[1:11]])
def inspect(src,version):
    folder=src/f'drawing/07/v{version}/test-fit/four'
    info=read(folder/'shell/source_field.json')
    inputs=read(ROOT/f'jobs/rain-09/drawings/v{version}/feedback.json')
    base=src/'.cache/fields'
    field=next(p.parent for p in base.glob('*/field.json') if read(p)==info)
    assert digest(folder/'aligned.npz')==info['sha256']
    assert digest(folder/'raw.glb')==inputs['model']==read(folder/'fit.json')['source_sha256']
    offset=v.infer_offset(folder)
    assert offset==read(folder/'optical-fit.json')
    def query(f,meta,x,y,z):
        return v.use_offset(f,{**meta,'screen_drive':offset['drive_mm']},x,y,z)
    v.make_shell.query_grid=query
    try:
        with tempfile.TemporaryDirectory(dir=scratch) as temp:
            local=Path(temp)
            shutil.copyfile(field/'field.npy',local/'field.npy')
            outer,meta=v.make_shell.solid('head',local,info)
    finally:v.make_shell.query_grid=v.base_query
    save_np(scratch/f'v{version}-outer.npz',outer)
    print('v',version,'outer',meta,flush=True)
    gap=cfg()['joint_gap_mm']/2
    raw=outer-mold('head')
    bores=cut(raw,cut_tools('head',[]))
    result=dict(version=version,model=inputs['model'],field_source_sha256=info['sha256'],field_sha256=digest(field/'field.npy'),outer_sha256=digest(scratch/f'v{version}-outer.npz'),offset=offset,pre_split=meta,split_at_y_mm=gap)
    for name,piece in [('outside',outer),('inside',raw),('bored',bores)]:
        for label,m in (('whole',piece),('front',piece.trim_by_plane((0,1,0),gap)),('back',piece.trim_by_plane((0,-1,0),gap))):
            # Fully enclosed empty magnet bores produce negative-volume boundary
            # surfaces, not loose solids. Only count them after the seam is open.
            if name=='bored' and label=='whole':continue
            data=stats(m);result[name+'_'+label]=data
            print(version,name,label,data['components'],data['rest_mm3'],data['others'][:2],flush=True)
            if name=='bored' and label=='front':
                comps=split(m)
                result['front_pass']=data['rest_mm3']<=.09
                for i,c in enumerate(comps[1:5],1):
                    print('separation',clearance(c,comps[0]),flush=True)
                    data['others'][i-1]['separation_from_main']=clearance(c,comps[0])
    dump(scratch/f'v{version}-diagnosis.json',result)
if __name__=='__main__':
    scratch.mkdir(parents=True,exist_ok=True)
    assert v.protocol()==read(v.LOCK3)['protocol']
    for version in [18,17]:inspect(Path(sys.argv[1]),version)
